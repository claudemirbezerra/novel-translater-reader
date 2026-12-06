"""Identify the original published title of a novel, inventing nothing.

Uses only ``title_identify_v1.md``. The model answer is checked before it is
trusted: a malformed or self-contradictory answer is a failure, and a title
that is not written in the target language is dropped.
"""

import json
import re
from dataclasses import dataclass

from app.prompts import TITLE_IDENTIFY, load_prompt
from app.providers.ports import Llm, LlmError

_MODEL_OUTCOMES = ("single", "ambiguous", "unrecognized", "no_published_title")

# Characters that mark a title as written in the target language.
_SCRIPTS = {
    "ja": re.compile("[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f]"),
    "ko": re.compile("[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff]"),
}

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


class IdentificationError(Exception):
    """The model failed or its answer cannot be trusted. Nothing is stored."""


@dataclass(frozen=True)
class Identification:
    outcome: str
    titles: list[str]
    prompt_version: str | None


def normalize_title(typed_title: str) -> str:
    """Collapse whitespace so a typed title stays on one line of the prompt."""
    return " ".join(typed_title.split())


def _parse(raw: str) -> tuple[str, list[str]]:
    match = _FENCE.match(raw)
    text = match.group(1) if match else raw
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise IdentificationError("model answer is not JSON") from exc
    if not isinstance(data, dict):
        raise IdentificationError("model answer is not an object")

    outcome = data.get("outcome")
    if outcome not in _MODEL_OUTCOMES:
        raise IdentificationError(f"unknown outcome: {outcome!r}")

    raw_candidates = data.get("candidates", [])
    if not isinstance(raw_candidates, list):
        raise IdentificationError("candidates is not a list")
    titles: list[str] = []
    for item in raw_candidates:
        title = item.get("original_title") if isinstance(item, dict) else None
        if not isinstance(title, str) or not title.strip():
            raise IdentificationError("candidate without an original_title")
        titles.append(title.strip())

    expected = {
        "single": len(titles) == 1,
        "ambiguous": len(titles) >= 2,
        "unrecognized": not titles,
        "no_published_title": not titles,
    }
    if not expected[outcome]:
        raise IdentificationError(f"{outcome} does not match {len(titles)} candidates")
    return outcome, titles


def identify_title(llm: Llm, typed_title: str, target_language: str) -> Identification:
    title = normalize_title(typed_title)
    if not title:
        return Identification("empty_title", [], None)

    prompt = load_prompt(TITLE_IDENTIFY)
    try:
        raw = llm.complete(
            system=prompt.text,
            user=f"target_language: {target_language}\ntitle: {title}",
        )
    except LlmError as exc:
        raise IdentificationError("model call failed") from exc

    outcome, titles = _parse(raw)
    if outcome in ("unrecognized", "no_published_title"):
        return Identification(outcome, [], prompt.version)

    # Same title twice is one novel. A title not written in the target
    # language is not the published title, so it is dropped, not shown.
    unique = list(dict.fromkeys(titles))
    in_language = [t for t in unique if _SCRIPTS[target_language].search(t)]
    if not in_language:
        return Identification("no_published_title", [], prompt.version)
    outcome = "single" if len(in_language) == 1 else "ambiguous"
    return Identification(outcome, in_language, prompt.version)
