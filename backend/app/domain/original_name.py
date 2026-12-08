"""Extract published original titles from organic search results.

Each candidate is a contiguous span taken from a single result title or
snippet. Nothing is invented and the LLM is never called.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.domain.title_verify import _squash
from app.providers.ports import SearchResult

# Hiragana, katakana (incl. halfwidth), CJK ideographs, hangul.
_SCRIPT_CHARS = (
    "\u3040-\u30ff\u31f0-\u31ff"
    "\u3400-\u4dbf\u4e00-\u9fff"
    "\uff66-\uff9f"
    "\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff"
)
_SCRIPT_RE = re.compile(f"[{_SCRIPT_CHARS}]")
_ALLOWED_EXTRAS = frozenset(" \u3000～〜~ー・")
_EDGE_TRIM = frozenset(" \u3000")
_MARKERS = re.compile(
    r"(?i)(?:original\s+name|original\s+title|原題|原作名)\s*[:：]?\s*(.+?)"
    r"(?=\s*[|｜\n]|$)"
)
_DROP_PHRASES = frozenset({_squash("original name"), _squash("original title")})


def _script_spans(text: str) -> list[str]:
    """Contiguous script spans with spaces / ～〜~ー・ allowed; ≥2 script chars."""
    spans: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if not _SCRIPT_RE.match(text[i]):
            i += 1
            continue
        start = i
        script_count = 0
        while i < n and (_SCRIPT_RE.match(text[i]) or text[i] in _ALLOWED_EXTRAS):
            if _SCRIPT_RE.match(text[i]):
                script_count += 1
            i += 1
        end = i
        # Trim only whitespace at the edges; keep ～〜~ー・ as part of the title.
        while end > start and text[end - 1] in _EDGE_TRIM:
            end -= 1
        while start < end and text[start] in _EDGE_TRIM:
            start += 1
        if script_count >= 2 and end > start:
            spans.append(text[start:end])
    return spans


def _marker_phrases(text: str) -> list[str]:
    """Take the phrase after a marker; prefer a script span inside it when present."""
    found: list[str] = []
    for match in _MARKERS.finditer(text):
        phrase = match.group(1).strip()
        if not phrase:
            continue
        spans = _script_spans(phrase)
        if spans:
            found.extend(spans)
        else:
            found.append(phrase)
    return found


def _from_field(text: str) -> list[str]:
    return [*_script_spans(text), *_marker_phrases(text)]


def _drop_prefixes(titles: list[str]) -> list[str]:
    """If one candidate is a prefix of another, keep only the longer."""
    kept: list[str] = []
    for title in titles:
        if any(other != title and other.startswith(title) for other in titles):
            continue
        kept = [k for k in kept if not title.startswith(k) or title == k]
        if title not in kept:
            kept.append(title)
    return kept


def extract_original_titles(typed_title: str, results: Sequence[SearchResult]) -> list[str]:
    """Return distinct original-title surfaces found in organic results, in order."""
    typed_squash = _squash(typed_title)
    ordered: list[str] = []
    seen: set[str] = set()

    for result in results:
        for field in (result.title, result.snippet or ""):
            for candidate in _from_field(field):
                squashed = _squash(candidate)
                if not squashed or squashed == typed_squash or squashed in _DROP_PHRASES:
                    continue
                if candidate in seen:
                    continue
                seen.add(candidate)
                ordered.append(candidate)

    return _drop_prefixes(ordered)
