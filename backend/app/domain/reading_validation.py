"""Validate a model answer before it becomes a stored Reading.

Documented length rule
----------------------
Each translated paragraph must stay within a ratio of its source paragraph,
with absolute slack so short lines and CJK→Portuguese expansion are not
rejected for ordinary literary rewriting:

- ``MIN_LENGTH_RATIO`` = 0.25 (translated may be shorter than the source)
- ``MAX_LENGTH_RATIO`` = 5.0 (Japanese/Korean → Portuguese often expands a lot)
- ``LENGTH_SLACK`` = 40 characters (added on both sides of the allowed band)

A paragraph outside that band is rejected as truncation or invention of bulk.
These checks catch dropped, merged, or wildly expanded paragraphs; they cannot
catch an invented sentence of similar length.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

MIN_LENGTH_RATIO = 0.25
MAX_LENGTH_RATIO = 5.0
LENGTH_SLACK = 40

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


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


def _strip_fence(raw: str) -> str:
    match = _FENCE.match(raw)
    return match.group(1) if match else raw


def _length_ok(source: str, translated: str) -> bool:
    src = len(source)
    out = len(translated)
    low = max(0, int(src * MIN_LENGTH_RATIO) - LENGTH_SLACK)
    high = int(src * MAX_LENGTH_RATIO) + LENGTH_SLACK
    return low <= out <= high


def validate_model_reading(
    raw: str,
    *,
    source_paragraphs: list[str],
    existing_glossary: dict[str, str],
) -> ValidatedReading:
    """Parse and check a literary model answer against the source paragraphs.

    ``existing_glossary`` maps ``source_form`` → current ``portuguese_form``.
    An update that changes that form is rejected.
    """
    try:
        data = json.loads(_strip_fence(raw))
    except ValueError as exc:
        raise ValidationError("model answer is not JSON") from exc
    if not isinstance(data, dict):
        raise ValidationError("model answer is not a JSON object")

    paragraphs = data.get("paragraphs")
    if not isinstance(paragraphs, list):
        raise ValidationError("paragraphs must be a list")
    if len(paragraphs) != len(source_paragraphs):
        raise ValidationError(
            f"paragraph count {len(paragraphs)} differs from source {len(source_paragraphs)}"
        )

    cleaned: list[str] = []
    for index, item in enumerate(paragraphs):
        if not isinstance(item, str):
            raise ValidationError(f"paragraph {index} is not a string")
        text = item.strip()
        if not text:
            raise ValidationError(f"paragraph {index} is empty")
        if not _length_ok(source_paragraphs[index], text):
            raise ValidationError(
                f"paragraph {index} length is outside the allowed ratio of its source"
            )
        cleaned.append(text)

    raw_glossary = data.get("glossary", [])
    if not isinstance(raw_glossary, list):
        raise ValidationError("glossary must be a list")

    updates: list[GlossaryUpdate] = []
    seen_in_response: dict[str, str] = {}
    for item in raw_glossary:
        if not isinstance(item, dict):
            raise ValidationError("glossary entry is not an object")
        source_form = item.get("source_form")
        portuguese_form = item.get("portuguese_form")
        original_shown = item.get("original_shown")
        if not isinstance(source_form, str) or not source_form.strip():
            raise ValidationError("glossary entry missing source_form")
        if not isinstance(portuguese_form, str) or not portuguese_form.strip():
            raise ValidationError("glossary entry missing portuguese_form")
        if not isinstance(original_shown, bool):
            raise ValidationError("glossary entry missing original_shown")
        source_form = source_form.strip()
        portuguese_form = portuguese_form.strip()
        if source_form in seen_in_response:
            raise ValidationError("glossary repeats a source_form in the same answer")
        existing = existing_glossary.get(source_form)
        if existing is not None and existing != portuguese_form:
            raise ValidationError(
                "glossary update changes an existing portuguese_form"
            )
        seen_in_response[source_form] = portuguese_form
        updates.append(
            GlossaryUpdate(
                source_form=source_form,
                portuguese_form=portuguese_form,
                original_shown=original_shown,
            )
        )

    return ValidatedReading(paragraphs=cleaned, glossary_updates=updates)
