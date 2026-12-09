"""Validate a model answer before it becomes a stored Reading.

Documented length rule
----------------------
Each translated paragraph must stay within a ratio of its source paragraph,
with absolute slack so short lines and CJK→Portuguese expansion are not
rejected for ordinary literary rewriting:

- ``MIN_LENGTH_RATIO`` = 0.25 (translated may be shorter than the source)
- ``MAX_LENGTH_RATIO`` = 5.0 (Japanese/Korean → Portuguese often expands a lot)
- ``LENGTH_SLACK`` = 40 characters (added on both sides of the allowed band)
- Short sources (≤ ``SHORT_SOURCE_CHARS``) also get an absolute ceiling of
  ``SHORT_SOURCE_MAX_ABS`` so brief dialogue / ellipses can become a full
  Portuguese sentence without failing the ratio math.

A paragraph outside that band is rejected as truncation or invention of bulk.
These checks catch dropped, merged, or wildly expanded paragraphs; they cannot
catch an invented sentence of similar length.

Glossary soft rules
-------------------
Soft models often repeat glossary keys or reinvent a stored Portuguese form.
Those slips are repaired instead of rejecting the whole answer:

- Duplicate ``source_form`` in the same answer → keep the first entry
- Update that changes an existing ``portuguese_form`` → keep the stored form
- Missing / stringy ``original_shown`` → coerce to a bool (default ``false``)
- Malformed glossary rows (missing forms, non-objects) → skip the row
- Non-list ``glossary`` → treat as empty

Paragraph-count soft rule
-------------------------
Soft models often split one source paragraph into several translated strings.
When the model returns **more** paragraphs than the source, the extras are
joined into the last slots so the counts match. Too few paragraphs still fail.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

MIN_LENGTH_RATIO = 0.25
MAX_LENGTH_RATIO = 5.0
LENGTH_SLACK = 40
SHORT_SOURCE_CHARS = 32
SHORT_SOURCE_MAX_ABS = 160

# Leftover hiragana/katakana/kanji/hangul after stripping justified spans.
# Reject when residue looks like untranslated prose, not a name in parentheses.
SOURCE_SCRIPT_MIN_CHARS = 10
SOURCE_SCRIPT_RATIO = 0.12

_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)
_SOURCE_SCRIPT = re.compile(
    r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af]+"
)
_PARENTHETICAL = re.compile(r"[（(][^）)]*[）)]")


class ValidationError(Exception):
    """The model answer cannot be trusted. Nothing is stored."""


@dataclass(frozen=True)
class GlossaryUpdate:
    source_form: str
    portuguese_form: str
    original_shown: bool


@dataclass(frozen=True)
class ValidatedReading:
    paragraphs: list[str]
    glossary_updates: list[GlossaryUpdate]


def _balanced_object(text: str) -> str | None:
    """Return the first top-level ``{...}`` span, respecting JSON strings."""
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(text)):
        ch = text[index]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None


def _parse_json_object(raw: str) -> object:
    """Parse a JSON object from a soft-model answer.

    Accepts bare JSON, fenced blocks, or an object buried in surrounding prose.
    """
    text = raw.strip()
    candidates: list[str] = [text]
    fenced = _FENCE.search(text)
    if fenced is not None:
        candidates.append(fenced.group(1).strip())
    embedded = _balanced_object(text)
    if embedded is not None:
        candidates.append(embedded)

    seen: set[str] = set()
    last_error: ValueError | None = None
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        try:
            return json.loads(candidate)
        except ValueError as exc:
            last_error = exc
    raise ValidationError("model answer is not JSON") from last_error


def _length_ok(source: str, translated: str) -> bool:
    src = len(source)
    out = len(translated)
    low = max(0, int(src * MIN_LENGTH_RATIO) - LENGTH_SLACK)
    high = int(src * MAX_LENGTH_RATIO) + LENGTH_SLACK
    if src <= SHORT_SOURCE_CHARS:
        high = max(high, SHORT_SOURCE_MAX_ABS)
    return low <= out <= high


def _fit_paragraph_count(paragraphs: list[str], expected: int) -> list[str]:
    """Join extra paragraphs when the model over-splits the source."""
    if expected < 1:
        raise ValidationError("source paragraph count must be at least 1")
    if len(paragraphs) < expected:
        raise ValidationError(
            f"paragraph count {len(paragraphs)} differs from source {expected}"
        )
    if len(paragraphs) == expected:
        return paragraphs
    head = paragraphs[: expected - 1]
    tail = " ".join(paragraphs[expected - 1 :]).strip()
    if not tail:
        raise ValidationError(f"paragraph {expected - 1} is empty")
    return head + [tail]


def _coerce_original_shown(value: object) -> bool:
    """Soft models omit or stringify this flag; default to false when absent."""
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes"}:
            return True
        if normalized in {"false", "0", "no", ""}:
            return False
    return False


def _source_script_residue_chars(text: str, justified_forms: set[str]) -> int:
    """Count CJK/hangul left after removing glossary forms and parentheticals."""
    cleaned = text
    for form in sorted(justified_forms, key=len, reverse=True):
        if form:
            cleaned = cleaned.replace(form, "")
    cleaned = _PARENTHETICAL.sub("", cleaned)
    return sum(len(match) for match in _SOURCE_SCRIPT.findall(cleaned))


def _assert_no_substantial_source_script(
    paragraphs: list[str], justified_forms: set[str]
) -> None:
    for index, paragraph in enumerate(paragraphs):
        residue = _source_script_residue_chars(paragraph, justified_forms)
        if residue < SOURCE_SCRIPT_MIN_CHARS:
            continue
        compact = len(re.sub(r"\s+", "", paragraph)) or 1
        if residue / compact >= SOURCE_SCRIPT_RATIO:
            raise ValidationError(
                f"paragraph {index} still contains substantial source-script prose "
                f"(residue={residue} chars)"
            )


def validate_model_reading(
    raw: str,
    *,
    source_paragraphs: list[str],
    existing_glossary: dict[str, str],
) -> ValidatedReading:
    """Parse and check a literary model answer against the source paragraphs.

    ``existing_glossary`` maps ``source_form`` → current ``portuguese_form``.
    Conflicting glossary rows and over-split paragraphs are repaired.
    """
    data = _parse_json_object(raw)
    if not isinstance(data, dict):
        raise ValidationError("model answer is not a JSON object")

    paragraphs = data.get("paragraphs")
    if not isinstance(paragraphs, list):
        raise ValidationError("paragraphs must be a list")

    stripped: list[str] = []
    for index, item in enumerate(paragraphs):
        if not isinstance(item, str):
            raise ValidationError(f"paragraph {index} is not a string")
        text = item.strip()
        if not text:
            raise ValidationError(f"paragraph {index} is empty")
        stripped.append(text)

    cleaned = _fit_paragraph_count(stripped, len(source_paragraphs))
    for index, text in enumerate(cleaned):
        if not _length_ok(source_paragraphs[index], text):
            raise ValidationError(
                f"paragraph {index} length is outside the allowed ratio of its source "
                f"(source={len(source_paragraphs[index])}, translated={len(text)})"
            )

    raw_glossary = data.get("glossary", [])
    if raw_glossary is None:
        raw_glossary = []
    if not isinstance(raw_glossary, list):
        # Soft models sometimes emit an object or string here; ignore it.
        raw_glossary = []

    updates: list[GlossaryUpdate] = []
    seen_in_response: dict[str, str] = {}
    for item in raw_glossary:
        if not isinstance(item, dict):
            continue
        source_form = item.get("source_form")
        portuguese_form = item.get("portuguese_form")
        if not isinstance(source_form, str) or not source_form.strip():
            continue
        if not isinstance(portuguese_form, str) or not portuguese_form.strip():
            continue
        original_shown = _coerce_original_shown(item.get("original_shown"))
        source_form = source_form.strip()
        portuguese_form = portuguese_form.strip()
        if source_form in seen_in_response:
            # Soft models often emit the same name twice; keep the first row.
            continue
        existing = existing_glossary.get(source_form)
        if existing is not None and existing != portuguese_form:
            # Keep the stored Portuguese form so names stay stable across chapters.
            portuguese_form = existing
        seen_in_response[source_form] = portuguese_form
        updates.append(
            GlossaryUpdate(
                source_form=source_form,
                portuguese_form=portuguese_form,
                original_shown=original_shown,
            )
        )

    justified = set(existing_glossary) | set(seen_in_response)
    _assert_no_substantial_source_script(cleaned, justified)

    return ValidatedReading(paragraphs=cleaned, glossary_updates=updates)
