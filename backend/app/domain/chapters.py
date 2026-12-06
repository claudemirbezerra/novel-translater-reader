"""Chapter links of one page, in document order.

The page is never turned into a chapter: only anchors count. Anchors are
collected, cleaned (mailto, javascript, empty, fragment-only, site chrome),
grouped by the *shape* of their address, and the group that looks like a
sequence of chapters is the list. When no group qualifies the result is empty,
which the caller reports as ``no_chapters``.

A group qualifies when it has at least two distinct addresses and either most
of its links carry a chapter word (in the path or in the title, in several
languages) or the numbers in its addresses run strictly up or strictly down.
If the page has no such group outside the site chrome, a second pass also looks
inside ``nav``, ``aside`` and ``form`` (a table of contents may live there), but then
requires chapter words, since a menu is also a numbered list of links.
"""

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urldefrag, urljoin, urlsplit

MIN_CHAPTERS = 2
_HINT_SHARE = 0.6

_VOID = frozenset(
    "area base br col embed hr img input link meta param source track wbr".split()
)
# Never a chapter list: the page frame, comments, sign-in.
_HARD_TAGS = frozenset({"header", "footer", "template", "button", "select"})
_HARD_ROLES = frozenset({"banner", "contentinfo"})
_HARD_TOKENS = frozenset({"comment", "comments", "login", "signup", "register"})
# Usually chrome, but a table of contents is sometimes inside it (and some old
# sites wrap the whole page in one <form>).
_SOFT_TAGS = frozenset({"nav", "aside", "form"})
_SOFT_ROLES = frozenset({"navigation", "complementary", "form", "search"})
_SOFT_TOKENS = frozenset(
    {"sidebar", "navbar", "breadcrumb", "breadcrumbs", "related", "recommend", "advert", "ads"}
)

_PATH_WORDS = frozenset(
    "chapter chapters chap episode episodes capitulo capitulos cap ch ep part".split()
)
_TITLE_HINT = re.compile(
    r"(?:\b(?:chapter|chap|episode|capitulo|capítulo|cap|ch|ep|prologue|epilogue)\b\.?\s*\d*"
    r"|第\s*[0-9０-９一二三四五六七八九十百千]+\s*[話话章回節节]"
    r"|제\s*\d+\s*[화장]|\d+\s*화|プロローグ|エピローグ|序章|終章)",
    re.IGNORECASE,
)
_SKIPPED_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:", "blob:")
_DIGITS = re.compile(r"\d+")
_WHITESPACE = re.compile(r"\s+")
_QUERY_ONLY_KEYS = frozenset({"page", "p", "pg", "paged", "offset", "start", "sort", "order"})


@dataclass(frozen=True)
class ChapterLink:
    title: str
    url: str


@dataclass
class _Anchor:
    url: str
    title: str
    hard: bool  # inside the frame, comments or sign-in
    soft: bool  # inside nav/aside or similar


def _tokens(*values: str | None) -> set[str]:
    found: set[str] = set()
    for value in values:
        if value:
            found.update(t for t in re.split(r"[^a-z0-9]+", value.lower()) if t)
    return found


class _Collector(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self._base = base_url
        self._stack: list[tuple[str, bool, bool]] = []  # (tag, hard, soft)
        self._open: tuple[str | None, bool, bool] | None = None
        self._text: list[str] = []
        self.anchors: list[_Anchor] = []

    # -- structure -------------------------------------------------------

    def _classify(self, tag: str, attrs: dict[str, str | None]) -> tuple[bool, bool]:
        role = (attrs.get("role") or "").strip().lower()
        tokens = _tokens(attrs.get("class"), attrs.get("id"))
        hard = tag in _HARD_TAGS or role in _HARD_ROLES or bool(tokens & _HARD_TOKENS)
        soft = tag in _SOFT_TAGS or role in _SOFT_ROLES or bool(tokens & _SOFT_TOKENS)
        return hard, soft

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "a":
            self._close_anchor()  # an <a> never contains another <a>
            hard = any(h for _, h, _ in self._stack)
            soft = any(s for _, _, s in self._stack)
            self._open = (values.get("href"), hard, soft)
            self._text = []
        if tag in _VOID:
            return
        hard, soft = self._classify(tag, values)
        self._stack.append((tag, hard, soft))
        if tag == "a":
            # The anchor's own attributes do not make its link chrome.
            self._stack[-1] = (tag, False, False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID:
            return
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._close_anchor()
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if self._open is not None:
            self._text.append(data)

    def close(self) -> None:
        super().close()
        self._close_anchor()

    # -- anchors ---------------------------------------------------------

    def _close_anchor(self) -> None:
        if self._open is None:
            return
        href, hard, soft = self._open
        # Text nodes of different elements are separate words ("Title" + "2018-03-14").
        title = _WHITESPACE.sub(" ", " ".join(self._text)).strip()
        self._open = None
        self._text = []
        url = _resolve(self._base, href)
        if url and title:
            self.anchors.append(_Anchor(url=url, title=title, hard=hard, soft=soft))


def _resolve(base: str, href: str | None) -> str | None:
    """An absolute http(s) address without fragment, or None for anything else."""
    if href is None:
        return None
    href = href.strip()
    if not href or href.startswith("#") or href.lower().startswith(_SKIPPED_SCHEMES):
        return None
    try:
        absolute, _ = urldefrag(urljoin(base, href))
        parts = urlsplit(absolute)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not host:
        return None
    return absolute


def _same_page_variant(url: str, base: str) -> bool:
    """The page itself with another query (pagination, sorting) is not a chapter."""
    a, b = urlsplit(url), urlsplit(base)
    if (a.hostname or "").lower() != (b.hostname or "").lower():
        return False
    if a.path.rstrip("/") != b.path.rstrip("/"):
        return False
    keys = {k.lower() for k, _ in parse_qsl(a.query, keep_blank_values=True)}
    return not a.query or keys <= _QUERY_ONLY_KEYS or a.query == b.query


def _shape(url: str) -> tuple[str, str, str, str]:
    """Group key: host, parent folder, the form of the last segment, query keys."""
    parts = urlsplit(url)
    segments = [s for s in parts.path.split("/") if s]
    last = segments[-1] if segments else ""
    parent = "/" + "/".join(segments[:-1])  # kept exact: /works/100 and /works/200 differ
    form = _DIGITS.sub("#", last) if _DIGITS.search(last) else "{slug}"
    keys = ",".join(sorted(k.lower() for k, _ in parse_qsl(parts.query, keep_blank_values=True)))
    return ((parts.hostname or "").lower(), parent, form, keys)


def _has_hint(anchor: _Anchor) -> bool:
    path = urlsplit(anchor.url).path
    words = {_DIGITS.sub("", t) for t in re.split(r"[^a-z0-9]+", path.lower()) if t}
    return bool(words & _PATH_WORDS) or bool(_TITLE_HINT.search(anchor.title))


def _number(url: str) -> int | None:
    parts = urlsplit(url)
    runs = _DIGITS.findall(parts.path) or _DIGITS.findall(parts.query)
    return int(runs[-1]) if runs else None


def _monotonic(urls: list[str]) -> bool:
    numbers = [_number(u) for u in urls]
    if any(n is None for n in numbers):
        return False
    pairs = list(zip(numbers, numbers[1:]))
    return all(a < b for a, b in pairs) or all(a > b for a, b in pairs)  # type: ignore[operator]


def _dedupe(anchors: list[_Anchor]) -> list[_Anchor]:
    """One entry per address, at its first place, with its longest title."""
    first: dict[str, _Anchor] = {}
    for anchor in anchors:
        known = first.get(anchor.url)
        if known is None:
            first[anchor.url] = _Anchor(anchor.url, anchor.title, anchor.hard, anchor.soft)
        elif len(anchor.title) > len(known.title):
            known.title = anchor.title
    return list(first.values())


def _segments(path: str) -> list[str]:
    return [s for s in path.split("/") if s]


def _under_page(members: list[_Anchor], base_url: str) -> bool:
    """The group lives on the submitted page's host and in its folder (or a parent of it)."""
    page, group = urlsplit(base_url), urlsplit(members[0].url)
    if (page.hostname or "").lower() != (group.hostname or "").lower():
        return False
    mine, folder = _segments(page.path), _segments(group.path)[:-1]
    shared = min(len(mine), len(folder))
    return mine[:shared] == folder[:shared]


def _pick(anchors: list[_Anchor], base_url: str, *, need_hint: bool) -> list[_Anchor]:
    """The qualifying group that most looks like this page's chapters.

    Chapter words outrank a mere run of numbers (a list of ``/users/1..3`` is a
    numbered sequence too), then a group under the submitted page outranks one
    elsewhere, then the bigger group wins. The earliest group wins a full tie.
    """
    clusters: dict[tuple[str, str, str, str], list[_Anchor]] = {}
    for anchor in anchors:
        clusters.setdefault(_shape(anchor.url), []).append(anchor)

    best: list[_Anchor] = []
    best_rank: tuple[bool, bool, int] = (False, False, 0)
    for members in clusters.values():
        if len(members) < MIN_CHAPTERS:
            continue
        hinted = sum(_has_hint(a) for a in members) / len(members) >= _HINT_SHARE
        sequential = not need_hint and _monotonic([a.url for a in members])
        if not (hinted or sequential):
            continue
        rank = (hinted, _under_page(members, base_url), len(members))
        if rank > best_rank:
            best, best_rank = members, rank
    return best


def extract_chapter_links(html: str, base_url: str) -> list[ChapterLink]:
    """The chapter links of ``html`` in page order, or ``[]`` when there is no sequence."""
    collector = _Collector(base_url)
    try:
        collector.feed(html)
        collector.close()
    except Exception:  # noqa: BLE001 - a page the parser rejects has no usable chapters
        return []

    candidates = [a for a in collector.anchors if not _same_page_variant(a.url, base_url)]
    # Filter before de-duplicating: a chapter also linked from the header is still a chapter.
    outside_chrome = _dedupe([a for a in candidates if not a.hard and not a.soft])
    chosen = _pick(outside_chrome, base_url, need_hint=False)
    if not chosen:
        chosen = _pick(_dedupe([a for a in candidates if not a.hard]), base_url, need_hint=True)
    return [ChapterLink(title=a.title, url=a.url) for a in chosen]