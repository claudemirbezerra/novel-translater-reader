"""Build the Portuguese reading of one chapter.

Non-Portuguese text goes through the active ``LITERARY`` prompt (``literary_pt_v2``).
Every model answer is validated before storage. A rejected answer never replaces
a prior Reading; with no prior Reading the chapter surfaces an error instead of
partial text. Cached readings keyed by ``prompt_version`` + ``source_hash`` keep
older versions (e.g. ``literary_pt_v1``) valid until the source or prompt changes.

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
    ValidationError,
    validate_model_reading,
)
from app.persistence import reading as store
from app.persistence import works
from app.prompts import LITERARY, load_prompt
from app.providers.ports import FetchError, LlmError

logger = logging.getLogger(__name__)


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


def _user_message(text: str, entries: list[store.GlossaryEntryRecord]) -> str:
    return (
        "## Glossário\n"
        f"{_format_glossary(entries)}\n\n"
        "## Texto\n"
        f"{text}"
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
        prior is not None
        and prior.source_hash == content_hash
        and prior.prompt_version == prompt.version
    ):
        # Cache hit: refresh the source row only, no model call.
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

    # Read glossary before the model call; no writes until generation finishes.
    glossary = store.list_glossary(conn, work_id)
    existing_forms = {e.source_form: e.portuguese_form for e in glossary}

    try:
        raw = providers.llm.complete(
            system=prompt.text,
            user=_user_message(text, glossary),
        )
        validated = validate_model_reading(
            raw,
            source_paragraphs=paragraphs,
            existing_glossary=existing_forms,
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
