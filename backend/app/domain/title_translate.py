"""Batch literal title translation via ``title_translate_v1`` and the ``Llm`` port.

Portuguese titles are copied without calling the model. On ``LlmError`` or a
malformed reply, missing translations stay null — callers must not fail the work.
"""

from __future__ import annotations

import json
import re

from app.prompts import TITLE_TRANSLATE, load_prompt
from app.providers.ports import LanguageId, Llm, LlmError

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def translate_titles(
    llm: Llm,
    language: LanguageId,
    titles: list[str],
) -> list[str | None]:
    """Return Portuguese titles aligned with ``titles`` (null where unavailable)."""
    if not titles:
        return []

    result: list[str | None] = [None] * len(titles)
    pending_indexes: list[int] = []
    pending_texts: list[str] = []

    for index, title in enumerate(titles):
        text = title.strip()
        if not text:
            continue
        if language.is_portuguese(text):
            result[index] = text
            continue
        pending_indexes.append(index)
        pending_texts.append(text)

    if not pending_texts:
        return result

    prompt = load_prompt(TITLE_TRANSLATE)
    user = json.dumps({"titles": pending_texts}, ensure_ascii=False)
    try:
        raw = llm.complete(system=prompt.text, user=user)
        translated = _parse_titles(raw, expected=len(pending_texts))
    except (LlmError, ValueError, TypeError, json.JSONDecodeError):
        return result

    for index, value in zip(pending_indexes, translated, strict=True):
        cleaned = value.strip() if isinstance(value, str) else ""
        result[index] = cleaned or None
    return result


def _parse_titles(raw: str, *, expected: int) -> list[str]:
    text = _FENCE.sub("", raw.strip()).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("title translate reply must be an object")
    titles = data.get("titles")
    if not isinstance(titles, list) or len(titles) != expected:
        raise ValueError("title translate reply length mismatch")
    if not all(isinstance(item, str) for item in titles):
        raise ValueError("title translate reply items must be strings")
    return titles
