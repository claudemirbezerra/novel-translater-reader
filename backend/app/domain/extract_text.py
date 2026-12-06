"""Extract the main plain text of a chapter page.

Site chrome (script, style, header, footer, nav, aside, form controls) is
dropped. Block elements become paragraph breaks; the result is split on blank
lines, the same rule the literary prompt and the Reading store use.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

_SKIP_TAGS = frozenset(
    {
        "head",
        "title",
        "meta",
        "link",
        "script",
        "style",
        "noscript",
        "template",
        "svg",
        "header",
        "footer",
        "nav",
        "aside",
        "form",
        "button",
        "select",
        "option",
        "iframe",
    }
)
_BLOCK_TAGS = frozenset(
    {
        "p",
        "div",
        "section",
        "article",
        "main",
        "br",
        "hr",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "blockquote",
        "pre",
    }
)
_VOID = frozenset(
    "area base br col embed hr img input link meta param source track wbr".split()
)
_WHITESPACE = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            # Void skip tags (meta, link) never emit an end tag; counting them
            # would leave the collector stuck in skip mode for the rest of the page.
            if tag not in _VOID:
                self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag in _BLOCK_TAGS:
            self._parts.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            if tag not in _VOID and self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag in _BLOCK_TAGS and tag != "br":
            self._parts.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if data:
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def extract_main_text(html: str) -> str:
    """Return the chapter body as plain text, paragraphs separated by blank lines."""
    collector = _TextCollector()
    try:
        collector.feed(html)
        collector.close()
    except Exception:
        # Broken HTML still yields whatever was collected.
        pass
    raw = collector.text()
    # Collapse horizontal whitespace; keep the blank-line paragraph structure.
    lines = [_WHITESPACE.sub(" ", line).strip() for line in raw.splitlines()]
    compacted = "\n".join(lines)
    paragraphs = [p.strip() for p in _BLANK_LINES.split(compacted) if p.strip()]
    return "\n\n".join(paragraphs)


def split_paragraphs(text: str) -> list[str]:
    """Split on blank lines; a text with no blank line is one paragraph."""
    stripped = text.strip()
    if not stripped:
        return []
    return [p.strip() for p in _BLANK_LINES.split(stripped) if p.strip()]
