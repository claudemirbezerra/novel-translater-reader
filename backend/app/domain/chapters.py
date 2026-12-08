"""Chapter links of one page, in document order.

Anchors are collected, cleaned, grouped by address shape, and the group that
looks like a chapter sequence is the list. The same HTML may also embed episode
objects (``application/json``, including ``__NEXT_DATA__``): extras reuse an
elected anchor's URL form with the episode ``id`` as the last path segment.

When no group qualifies the result is empty, which the caller reports as
``no_chapters``.
"""

import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urldefrag, urljoin, urlsplit, urlunsplit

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


@dataclass(frozen=True)
class ChapterExtraction:
    chapters: list[ChapterLink]
    incomplete: bool = False


@dataclass(frozen=True)
class _EmbeddedEpisode:
    id: str
    title: str
    published_at: str | None = None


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


_SCRIPT_JSON = re.compile(
    r"<script\b[^>]*\btype\s*=\s*[\"']application/json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
_NEXT_DATA = re.compile(
    r"<script\b[^>]*\bid\s*=\s*[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
_APOLLO_STATE = re.compile(
    r"__APOLLO_STATE__\s*=\s*(\{.*?})\s*;?\s*</script>",
    re.DOTALL,
)


def _json_blobs(html: str) -> list[object]:
    blobs: list[object] = []
    for pattern in (_NEXT_DATA, _SCRIPT_JSON, _APOLLO_STATE):
        for match in pattern.finditer(html):
            raw = match.group(1).strip()
            if not raw:
                continue
            try:
                blobs.append(json.loads(raw))
            except ValueError:
                continue
    return blobs


def _walk_json(node: object, episodes: list[_EmbeddedEpisode], totals: list[int]) -> None:
    if isinstance(node, dict):
        total = node.get("publicEpisodeCount")
        if isinstance(total, int) and total >= 0:
            totals.append(total)
        episode_id = node.get("id")
        title = node.get("title")
        if isinstance(episode_id, str) and isinstance(title, str) and episode_id and title.strip():
            published = node.get("publishedAt")
            episodes.append(
                _EmbeddedEpisode(
                    id=episode_id,
                    title=title.strip(),
                    published_at=published if isinstance(published, str) else None,
                )
            )
        for value in node.values():
            _walk_json(value, episodes, totals)
    elif isinstance(node, list):
        for item in node:
            _walk_json(item, episodes, totals)


def _last_segment(url: str) -> str:
    segments = _segments(urlsplit(url).path)
    return segments[-1] if segments else ""


def _id_fits_anchor_shape(episode_id: str, template_url: str) -> bool:
    last = _last_segment(template_url)
    if not last:
        return False
    return _DIGITS.sub("#", episode_id) == _DIGITS.sub("#", last)


def _swap_last_segment(url: str, episode_id: str) -> str:
    parts = urlsplit(url)
    segments = _segments(parts.path)
    if not segments:
        return url
    segments[-1] = episode_id
    path = "/" + "/".join(segments)
    if parts.path.endswith("/") and not path.endswith("/"):
        path += "/"
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, ""))


def _merge_embedded(
    anchors: list[ChapterLink], html: str
) -> tuple[list[ChapterLink], bool]:
    """Append embedded episodes whose ids fit an elected anchor URL shape."""
    if not anchors:
        return [], False

    template = anchors[0].url
    episodes: list[_EmbeddedEpisode] = []
    totals: list[int] = []
    for blob in _json_blobs(html):
        _walk_json(blob, episodes, totals)

    by_id: dict[str, _EmbeddedEpisode] = {}
    for episode in episodes:
        if not _id_fits_anchor_shape(episode.id, template):
            continue
        prior = by_id.get(episode.id)
        if prior is None or (
            (episode.published_at or "") > (prior.published_at or "")
        ):
            by_id[episode.id] = episode

    known_urls = {link.url for link in anchors}
    extras: list[ChapterLink] = []
    ordered = sorted(
        by_id.values(),
        key=lambda ep: (ep.published_at is None, ep.published_at or "", ep.id),
    )
    for episode in ordered:
        url = _swap_last_segment(template, episode.id)
        if url in known_urls:
            continue
        known_urls.add(url)
        extras.append(ChapterLink(title=episode.title, url=url))

    chapters = [*anchors, *extras]
    declared = max(totals) if totals else None
    incomplete = declared is not None and declared > len({c.url for c in chapters})
    return chapters, incomplete


def extract_chapter_links(html: str, base_url: str) -> ChapterExtraction:
    """Chapter links of ``html`` in page order, plus an incomplete-list flag."""
    collector = _Collector(base_url)
    try:
        collector.feed(html)
        collector.close()
    except Exception:  # noqa: BLE001 - a page the parser rejects has no usable chapters
        return ChapterExtraction(chapters=[])

    candidates = [a for a in collector.anchors if not _same_page_variant(a.url, base_url)]
    # Filter before de-duplicating: a chapter also linked from the header is still a chapter.
    outside_chrome = _dedupe([a for a in candidates if not a.hard and not a.soft])
    chosen = _pick(outside_chrome, base_url, need_hint=False)
    if not chosen:
        chosen = _pick(_dedupe([a for a in candidates if not a.hard]), base_url, need_hint=True)
    anchors = [ChapterLink(title=a.title, url=a.url) for a in chosen]
    chapters, incomplete = _merge_embedded(anchors, html)
    return ChapterExtraction(chapters=chapters, incomplete=incomplete)