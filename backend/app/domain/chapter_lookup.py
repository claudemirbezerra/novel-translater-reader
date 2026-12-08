"""Find a chapter the reader asked for on one work's page.

Uses the stored chapter list and, when ``chapters_incomplete`` is not false,
refetches that same ``source_url`` and merges as on reopen. Never invents a URL.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from app.deps import Providers
from app.domain import works as works_flow
from app.domain.chapters import extract_chapter_links
from app.persistence import works
from app.providers.ports import FetchError

NOT_ON_PAGE = "Esse capítulo não está nesta página."

# Episode number in a chapter title: 第12話, Episode 12, 12화, or a whole-number token.
_EPISODE_NUMBER = re.compile(
    r"(?:"
    r"第\s*([0-9０-９]+)\s*[話话章回節节]"
    r"|(?:episode|chapter|chap|cap[ií]tulo|cap|ep|ch)\.?\s*([0-9０-９]+)"
    r"|([0-9０-９]+)\s*화"
    r"|(?<![0-9０-９])([0-9０-９]+)(?![0-9０-９])"
    r")",
    re.IGNORECASE,
)
_FULLWIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class ChapterMatch:
    id: str
    title: str
    title_pt: str | None
    order_index: int


@dataclass(frozen=True)
class LookupResult:
    matches: list[ChapterMatch]
    work: works.WorkRecord | None = None
    message: str | None = None


class BlankQuery(Exception):
    """Query is empty or whitespace only."""


class WorkNotFound(Exception):
    """work_id does not exist."""


def _normalize_digits(text: str) -> str:
    return text.translate(_FULLWIDTH_DIGITS)


def _collapse(text: str) -> str:
    return _WHITESPACE.sub(" ", text.strip())


def _episode_number(title: str) -> int | None:
    """The episode number encoded in a chapter title, if any."""
    match = _EPISODE_NUMBER.search(title)
    if match is None:
        return None
    raw = next(g for g in match.groups() if g is not None)
    try:
        return int(_normalize_digits(raw))
    except ValueError:
        return None


def _titles_are_numbered(chapters: list[works.ChapterRecord]) -> bool:
    return any(_episode_number(c.title) is not None for c in chapters)


def _match_chapters(query: str, chapters: list[works.ChapterRecord]) -> list[works.ChapterRecord]:
    ordered = sorted(chapters, key=lambda c: c.order_index)
    collapsed = _collapse(query)
    if not collapsed:
        return []

    digit_query = _normalize_digits(collapsed)
    if digit_query.isdigit():
        number = int(digit_query)
        found: list[works.ChapterRecord] = []
        seen: set[str] = set()

        if _titles_are_numbered(ordered):
            for chapter in ordered:
                if _episode_number(chapter.title) == number and chapter.id not in seen:
                    found.append(chapter)
                    seen.add(chapter.id)

        # 1-based page position: always considered for a pure number so the
        # reader can choose when title-number and position disagree.
        if 1 <= number <= len(ordered):
            by_position = ordered[number - 1]
            if by_position.id not in seen:
                found.append(by_position)
                seen.add(by_position.id)
        return found

    needle = collapsed.casefold()
    return [c for c in ordered if needle in _collapse(c.title).casefold()]


def _to_matches(chapters: list[works.ChapterRecord]) -> list[ChapterMatch]:
    return [
        ChapterMatch(
            id=c.id,
            title=c.title,
            title_pt=c.title_pt,
            order_index=c.order_index,
        )
        for c in chapters
    ]


def _ensure_fresh_list(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
) -> works.WorkRecord:
    """Refetch and merge when the list may still be incomplete."""
    return works_flow.refresh_chapters_if_incomplete(conn, providers, work)


def lookup_by_work(
    conn: sqlite3.Connection,
    providers: Providers,
    work_id: str,
    query: str,
) -> LookupResult:
    if not _collapse(query):
        raise BlankQuery()
    record = works.get(conn, work_id)
    if record is None:
        raise WorkNotFound(work_id)
    refreshed = _ensure_fresh_list(conn, providers, record)
    conn.commit()
    matched = _match_chapters(query, refreshed.chapters)
    if not matched:
        return LookupResult(matches=[], message=NOT_ON_PAGE)
    return LookupResult(matches=_to_matches(matched))


def lookup_by_source_url(
    conn: sqlite3.Connection,
    providers: Providers,
    raw_url: str,
    query: str,
) -> LookupResult:
    if not _collapse(query):
        raise BlankQuery()
    source_url = works_flow.normalize_url(raw_url)

    existing = works.find_by_url(conn, source_url)
    if existing is not None:
        result = lookup_by_work(conn, providers, existing.id, query)
        if result.matches:
            current = works.get(conn, existing.id)
            return LookupResult(matches=result.matches, work=current)
        return result

    try:
        page = providers.fetch.fetch(source_url)
    except FetchError as exc:
        raise works_flow.PageUnreachable(source_url) from exc

    extraction = extract_chapter_links(page.html, page.url)
    if not extraction.chapters:
        return LookupResult(matches=[], message=NOT_ON_PAGE)

    # Match against extracted links before writing anything.
    provisional = [
        works.ChapterRecord(
            id=f"tmp-{i}",
            title=link.title,
            order_index=i,
            source_url=link.url,
        )
        for i, link in enumerate(extraction.chapters)
    ]
    matched_provisional = _match_chapters(query, provisional)
    if not matched_provisional:
        return LookupResult(matches=[], message=NOT_ON_PAGE)

    try:
        created = works.create(
            conn,
            source_url,
            [works.NewChapter(title=link.title, source_url=link.url) for link in extraction.chapters],
            chapters_incomplete=1 if extraction.incomplete else 0,
        )
        filled = works_flow.ensure_titles(conn, providers, created, html=page.html)
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        existing = works.find_by_url(conn, source_url)
        if existing is None:
            raise
        filled = works_flow.merge_fetched_chapters(
            conn, providers, existing, page.html, source_url
        )
        conn.commit()

    matched = _match_chapters(query, filled.chapters)
    if not matched:
        return LookupResult(matches=[], work=None, message=NOT_ON_PAGE)
    return LookupResult(matches=_to_matches(matched), work=filled)
