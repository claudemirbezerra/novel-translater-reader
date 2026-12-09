"""Build the Portuguese reading of one chapter.

Non-Portuguese text goes through the active ``LITERARY`` prompt (``literary_pt_v2``).
Every model answer is validated before storage. A rejected answer never replaces
a prior Reading; with no prior Reading the chapter surfaces an error instead of
partial text. Cached readings keyed by ``prompt_version`` + ``source_hash`` keep
older versions (e.g. ``literary_pt_v1``) valid until the source or prompt changes.

Long chapters are translated in paragraph batches so the model is less likely
to merge or drop paragraphs. A rejected batch is retried once before the
chapter fails. Nothing is stored until every batch validates.

Writes to SQLite happen only after external provider calls finish, so a slow
model request never holds a write lock.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from dataclasses import dataclass

from app.deps import Providers
from app.domain.extract_text import extract_main_text, split_paragraphs
from app.domain.reading_validation import (
    GlossaryUpdate,
    ValidatedReading,
    ValidationError,
    validate_model_reading,
)
from app.persistence import reading as store
from app.persistence import works
from app.prompts import LITERARY, load_prompt
from app.providers.ports import FetchError, Llm, LlmError

logger = logging.getLogger(__name__)

# Keep batches small for local models (Ollama 7b): large JSON answers often
# exceed the HTTP read timeout. Soft validation failures still split further.
PARAGRAPH_BATCH_SIZE = 8
# First attempt + one retry when the model answer fails validation.
BATCH_VALIDATION_ATTEMPTS = 2


class ChapterNotFound(Exception):
    """The work or chapter does not exist, or the chapter is not of this work."""


class ChapterEmpty(Exception):
    """The page has no legible body and there is no prior reading."""


class GenerationFailed(Exception):
    """The model failed or its answer was rejected, and there is no prior reading."""


@dataclass(frozen=True)
class ChapterReadingResult:
    chapter: works.ChapterRecord
    work_id: str
    paragraphs: list[str]
    served_from_cache: bool
    source_was_portuguese: bool
    prompt_version: str | None
    warning: str | None = None


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _paragraph_batches(paragraphs: list[str], size: int) -> list[list[str]]:
    if size < 1:
        raise ValueError("paragraph batch size must be at least 1")
    return [paragraphs[i : i + size] for i in range(0, len(paragraphs), size)]


def _format_glossary(entries: list[store.GlossaryEntryRecord]) -> str:
    if not entries:
        return "(vazio)"
    lines = []
    for entry in entries:
        shown = "true" if entry.original_shown else "false"
        lines.append(
            f"{entry.source_form} => {entry.portuguese_form} | original_shown={shown}"
        )
    return "\n".join(lines)


def _user_message(
    text: str,
    entries: list[store.GlossaryEntryRecord],
    *,
    paragraph_count: int | None = None,
) -> str:
    count_hint = ""
    if paragraph_count is not None:
        count_hint = (
            f"Este trecho tem {paragraph_count} parágrafos. "
            f"`paragraphs` deve ter exatamente {paragraph_count} strings.\n\n"
        )
    return (
        "## Glossário\n"
        f"{_format_glossary(entries)}\n\n"
        "## Texto\n"
        f"{count_hint}{text}"
    )


def _merge_glossary_entries(
    work_id: str,
    entries: list[store.GlossaryEntryRecord],
    updates: list[GlossaryUpdate],
) -> list[store.GlossaryEntryRecord]:
    """Fold batch glossary updates into the prompt glossary for later batches."""
    by_source = {entry.source_form: entry for entry in entries}
    for update in updates:
        previous = by_source.get(update.source_form)
        shown = update.original_shown
        if previous is not None:
            shown = previous.original_shown or update.original_shown
        by_source[update.source_form] = store.GlossaryEntryRecord(
            work_id=work_id,
            source_form=update.source_form,
            portuguese_form=update.portuguese_form,
            original_shown=shown,
        )
    return sorted(by_source.values(), key=lambda entry: entry.source_form)


def _translate_batch(
    llm: Llm,
    *,
    system: str,
    batch: list[str],
    glossary: list[store.GlossaryEntryRecord],
    existing_forms: dict[str, str],
    attempts: int,
) -> ValidatedReading:
    """Call the model for one batch; retry only on ValidationError."""
    user = _user_message(
        "\n\n".join(batch),
        glossary,
        paragraph_count=len(batch),
    )
    last_error: ValidationError | None = None
    for attempt in range(attempts):
        raw = llm.complete(system=system, user=user)
        try:
            return validate_model_reading(
                raw,
                source_paragraphs=batch,
                existing_glossary=existing_forms,
            )
        except ValidationError as exc:
            last_error = exc
            logger.warning(
                "batch validation failed (attempt %s/%s, %s paragraphs): %s",
                attempt + 1,
                attempts,
                len(batch),
                exc,
            )
    assert last_error is not None
    raise last_error


def _translate_paragraphs(
    llm: Llm,
    *,
    work_id: str,
    system: str,
    paragraphs: list[str],
    glossary: list[store.GlossaryEntryRecord],
    batch_size: int | None = None,
    validation_attempts: int | None = None,
) -> ValidatedReading:
    """Translate source paragraphs in batches; validate each batch before merging.

    When a batch fails validation after retries and has more than one paragraph,
    it is split in half and each half is translated separately. That keeps the
    default batch large for speed while recovering from soft-model drift.
    """
    size = PARAGRAPH_BATCH_SIZE if batch_size is None else batch_size
    attempts = (
        BATCH_VALIDATION_ATTEMPTS
        if validation_attempts is None
        else validation_attempts
    )
    if attempts < 1:
        raise ValueError("validation attempts must be at least 1")
    existing_forms = {entry.source_form: entry.portuguese_form for entry in glossary}
    working_glossary = list(glossary)
    translated: list[str] = []
    updates: list[GlossaryUpdate] = []

    def _accept(validated: ValidatedReading) -> None:
        nonlocal working_glossary
        translated.extend(validated.paragraphs)
        updates.extend(validated.glossary_updates)
        for update in validated.glossary_updates:
            existing_forms[update.source_form] = update.portuguese_form
        working_glossary = _merge_glossary_entries(
            work_id, working_glossary, validated.glossary_updates
        )

    def _translate_chunk(batch: list[str]) -> None:
        try:
            validated = _translate_batch(
                llm,
                system=system,
                batch=batch,
                glossary=working_glossary,
                existing_forms=existing_forms,
                attempts=attempts,
            )
        except ValidationError as exc:
            # Smaller batches help length/count drift; not malformed JSON/glossary.
            reason = str(exc).lower()
            can_split = len(batch) > 1 and (
                "length" in reason
                or "count" in reason
                or "empty" in reason
                or "not a string" in reason
            )
            if not can_split:
                raise
            mid = len(batch) // 2
            logger.warning(
                "splitting failed batch of %s paragraphs into %s + %s after: %s",
                len(batch),
                mid,
                len(batch) - mid,
                exc,
            )
            _translate_chunk(batch[:mid])
            _translate_chunk(batch[mid:])
            return
        _accept(validated)

    for batch in _paragraph_batches(paragraphs, size):
        _translate_chunk(batch)

    # First portuguese_form wins; OR original_shown across batches.
    coalesced: dict[str, GlossaryUpdate] = {}
    for update in updates:
        previous = coalesced.get(update.source_form)
        if previous is None:
            coalesced[update.source_form] = update
            continue
        coalesced[update.source_form] = GlossaryUpdate(
            source_form=previous.source_form,
            portuguese_form=previous.portuguese_form,
            original_shown=previous.original_shown or update.original_shown,
        )

    return ValidatedReading(
        paragraphs=translated, glossary_updates=list(coalesced.values())
    )


def _get_chapter(
    conn: sqlite3.Connection, work_id: str, chapter_id: str
) -> works.ChapterRecord:
    work = works.get(conn, work_id)
    if work is None:
        raise ChapterNotFound(work_id)
    for chapter in work.chapters:
        if chapter.id == chapter_id:
            return chapter
    raise ChapterNotFound(chapter_id)


def _to_glossary_records(
    work_id: str, updates: list[GlossaryUpdate]
) -> list[store.GlossaryEntryRecord]:
    return [
        store.GlossaryEntryRecord(
            work_id=work_id,
            source_form=u.source_form,
            portuguese_form=u.portuguese_form,
            original_shown=u.original_shown,
        )
        for u in updates
    ]


def _persist_source_and_reading(
    conn: sqlite3.Connection,
    *,
    work_id: str,
    chapter_id: str,
    text: str,
    content_hash: str,
    is_portuguese: bool,
    paragraphs: list[str],
    prompt_version: str | None,
    glossary_updates: list[GlossaryUpdate] | None = None,
) -> store.ReadingRecord:
    store.upsert_source(
        conn,
        chapter_id=chapter_id,
        text=text,
        content_hash=content_hash,
        is_portuguese=is_portuguese,
    )
    reading = store.upsert_reading(
        conn,
        chapter_id=chapter_id,
        paragraphs=paragraphs,
        prompt_version=prompt_version,
        source_hash=content_hash,
    )
    if glossary_updates:
        store.apply_glossary_updates(
            conn, work_id, _to_glossary_records(work_id, glossary_updates)
        )
    conn.commit()
    return reading


def read_chapter(
    conn: sqlite3.Connection,
    providers: Providers,
    work_id: str,
    chapter_id: str,
    *,
    refresh: bool = False,
) -> ChapterReadingResult:
    chapter = _get_chapter(conn, work_id, chapter_id)

    try:
        page = providers.fetch.fetch(chapter.source_url)
    except FetchError as exc:
        prior = store.get_reading(conn, chapter_id)
        if prior is not None:
            return ChapterReadingResult(
                chapter=chapter,
                work_id=work_id,
                paragraphs=prior.paragraphs,
                served_from_cache=True,
                source_was_portuguese=prior.prompt_version is None,
                prompt_version=prior.prompt_version,
                warning="Não foi possível abrir a página de origem; mantendo a leitura anterior.",
            )
        raise GenerationFailed("chapter page unreachable") from exc

    text = extract_main_text(page.html)
    paragraphs = split_paragraphs(text)
    prior = store.get_reading(conn, chapter_id)

    if not paragraphs:
        if prior is not None:
            return ChapterReadingResult(
                chapter=chapter,
                work_id=work_id,
                paragraphs=prior.paragraphs,
                served_from_cache=True,
                source_was_portuguese=prior.prompt_version is None,
                prompt_version=prior.prompt_version,
                warning="A origem veio vazia; mantendo a leitura anterior.",
            )
        raise ChapterEmpty(chapter_id)

    content_hash = _hash(text)
    is_portuguese = providers.language.is_portuguese(text)

    if is_portuguese:
        reading = _persist_source_and_reading(
            conn,
            work_id=work_id,
            chapter_id=chapter_id,
            text=text,
            content_hash=content_hash,
            is_portuguese=True,
            paragraphs=paragraphs,
            prompt_version=None,
        )
        return ChapterReadingResult(
            chapter=chapter,
            work_id=work_id,
            paragraphs=reading.paragraphs,
            served_from_cache=False,
            source_was_portuguese=True,
            prompt_version=None,
        )

    prompt = load_prompt(LITERARY)
    if (
        not refresh
        and prior is not None
        and prior.source_hash == content_hash
        and prior.prompt_version == prompt.version
    ):
        # Cache hit: refresh the source row only, no model call.
        # Explicit refresh=True skips this path (reader-requested retranslate).
        store.upsert_source(
            conn,
            chapter_id=chapter_id,
            text=text,
            content_hash=content_hash,
            is_portuguese=False,
        )
        conn.commit()
        return ChapterReadingResult(
            chapter=chapter,
            work_id=work_id,
            paragraphs=prior.paragraphs,
            served_from_cache=True,
            source_was_portuguese=False,
            prompt_version=prior.prompt_version,
        )

    # Read glossary before the model call; no writes until every batch finishes.
    glossary = store.list_glossary(conn, work_id)

    try:
        validated = _translate_paragraphs(
            providers.llm,
            work_id=work_id,
            system=prompt.text,
            paragraphs=paragraphs,
            glossary=glossary,
        )
    except (LlmError, ValidationError) as exc:
        if prior is not None:
            logger.warning(
                "keeping prior reading after model/validation failure: %s",
                exc,
                exc_info=exc,
            )
            return ChapterReadingResult(
                chapter=chapter,
                work_id=work_id,
                paragraphs=prior.paragraphs,
                served_from_cache=True,
                source_was_portuguese=False,
                prompt_version=prior.prompt_version,
                warning="A nova geração falhou; mantendo a leitura anterior.",
            )
        raise GenerationFailed(str(exc)) from exc

    try:
        reading = _persist_source_and_reading(
            conn,
            work_id=work_id,
            chapter_id=chapter_id,
            text=text,
            content_hash=content_hash,
            is_portuguese=False,
            paragraphs=validated.paragraphs,
            prompt_version=prompt.version,
            glossary_updates=validated.glossary_updates,
        )
    except ValueError as exc:
        # Glossary conflict that slipped past validation: treat as generation failure.
        conn.rollback()
        if prior is not None:
            logger.warning(
                "keeping prior reading after glossary conflict: %s",
                exc,
                exc_info=exc,
            )
            return ChapterReadingResult(
                chapter=chapter,
                work_id=work_id,
                paragraphs=prior.paragraphs,
                served_from_cache=True,
                source_was_portuguese=False,
                prompt_version=prior.prompt_version,
                warning="A nova geração falhou; mantendo a leitura anterior.",
            )
        raise GenerationFailed(str(exc)) from exc

    return ChapterReadingResult(
        chapter=chapter,
        work_id=work_id,
        paragraphs=reading.paragraphs,
        served_from_cache=False,
        source_was_portuguese=False,
        prompt_version=prompt.version,
    )
