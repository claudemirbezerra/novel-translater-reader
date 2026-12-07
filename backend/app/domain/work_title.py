"""Extract the work's source title from an already-fetched HTML page.

Order: ``og:title``, then ``<title>``, then the first text ``<h1>``. Returns
null when none is identifiable — never invent a novel title.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

_WHITESPACE = re.compile(r"\s+")


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = _WHITESPACE.sub(" ", text).strip()
    return cleaned or None


class _TitleCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.og_title: str | None = None
        self.doc_title: str | None = None
        self.h1: str | None = None
        self._in_title = False
        self._in_h1 = False
        self._title_parts: list[str] = []
        self._h1_parts: list[str] = []
        self._h1_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            prop = attrs_map.get("property", "").lower()
            name = attrs_map.get("name", "").lower()
            if prop == "og:title" or name == "og:title":
                if self.og_title is None:
                    self.og_title = _clean(attrs_map.get("content"))
            return
        if tag == "title" and self.doc_title is None:
            self._in_title = True
            self._title_parts = []
            return
        if tag == "h1" and self.h1 is None:
            self._in_h1 = True
            self._h1_depth = 1
            self._h1_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self._in_title = False
            if self.doc_title is None:
                self.doc_title = _clean("".join(self._title_parts))
            return
        if self._in_h1:
            if tag == "h1":
                self._h1_depth -= 1
                if self._h1_depth <= 0:
                    self._in_h1 = False
                    if self.h1 is None:
                        self.h1 = _clean("".join(self._h1_parts))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
        elif self._in_h1:
            self._h1_parts.append(data)


def extract_source_title(html: str) -> str | None:
    """Return the best identifiable work title from ``html``, or null."""
    collector = _TitleCollector()
    try:
        collector.feed(html)
        collector.close()
    except Exception:
        return None
    return collector.og_title or collector.doc_title or collector.h1
