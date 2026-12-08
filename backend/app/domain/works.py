"""Open a work from an address: validate, fetch that one page, list its chapters.

A work exists only when the page was reached and lists a sequence of chapters.
Nothing is written before then, so a failure leaves no phantom work on the shelf.

After chapters are stored, source/work titles are filled best-effort: extract
``source_title`` from the HTML and translate titles via ``title_translate_v1``.
Translation failure leaves ``title_pt`` null and never fails the open.

Reopening a work whose ``chapters_incomplete`` is null or 1 refetches the same
``source_url`` once and merges newly found chapter URLs without deleting rows.
"""

import sqlite3
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from app.deps import Providers
from app.domain.chapters import extract_chapter_links
from app.domain.title_translate import translate_titles
from app.domain.work_title import extract_source_title
from app.persistence import works
from app.providers.ports import FetchError

MAX_URL_LENGTH = 2048


class InvalidUrl(Exception):
    """The address is empty, malformed, or not http(s)."""


class PageUnreachable(Exception):
    """The page could not be downloaded."""


class NoChapters(Exception):
    """The page does not present a sequence of chapters."""


@dataclass(frozen=True)
class OpenedWork:
    work: works.WorkRecord
    already_existed: bool


def normalize_url(raw: str) -> str:
    """The address the work is keyed by: trimmed, lower-case scheme and host, no fragment.

    An address with a user name or password is invalid: the credential would be
    stored, listed on the shelf and sent to the host.
    """
    text = raw.strip()
    if not text or len(text) > MAX_URL_LENGTH or any(c.isspace() or ord(c) < 32 for c in text):
        raise InvalidUrl("the address is not valid")
    try:
        parts = urlsplit(text)
        host = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise InvalidUrl("the address is not valid") from exc
    if parts.scheme.lower() not in ("http", "https") or not host:
        raise InvalidUrl("the address is not valid")
    if parts.username is not None or parts.password is not None:
        # Never stored, shown or forwarded; the message does not echo the address.
        raise InvalidUrl("the address carries credentials")
    netloc = host.lower() if ":" not in host else f"[{host.lower()}]"
    if port is not None:
        netloc = f"{netloc}:{port}"
    return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, ""))


def _titles_incomplete(work: works.WorkRecord) -> bool:
    if work.source_title is None or work.title_pt is None:
        return True
    return any(chapter.title_pt is None for chapter in work.chapters)


def _apply_titles(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
    *,
    html: str | None,
) -> works.WorkRecord:
    """Fill missing source_title / title_pt without failing the caller."""
    source_title = work.source_title
    if source_title is None and html is not None:
        source_title = extract_source_title(html)
        if source_title is not None:
            works.update_work_titles(conn, work.id, source_title=source_title)

    if source_title is None and work.source_title is None and html is None:
        try:
            page = providers.fetch.fetch(work.source_url)
        except FetchError:
            page = None
        if page is not None:
            source_title = extract_source_title(page.html)
            if source_title is not None:
                works.update_work_titles(conn, work.id, source_title=source_title)

    current = works.get(conn, work.id)
    if current is None:
        return work
    source_title = current.source_title

    need_work = source_title is not None and current.title_pt is None
    need_chapters = [c for c in current.chapters if c.title_pt is None and c.title.strip()]
    batch: list[str] = []
    if need_work and source_title is not None:
        batch.append(source_title)
    batch.extend(c.title for c in need_chapters)

    if batch:
        translated = translate_titles(providers.llm, providers.language, batch)
        cursor = 0
        if need_work:
            works.update_work_titles(conn, current.id, title_pt=translated[cursor])
            cursor += 1
        for chapter, title_pt in zip(need_chapters, translated[cursor:], strict=True):
            works.update_chapter_title_pt(conn, chapter.id, title_pt)

    refreshed = works.get(conn, work.id)
    return refreshed if refreshed is not None else work


def ensure_titles(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
    *,
    html: str | None = None,
) -> works.WorkRecord:
    """Best-effort title fill; safe to call on open and get when fields are missing."""
    if not _titles_incomplete(work):
        return work
    return _apply_titles(conn, providers, work, html=html)


def _should_refetch_chapters(work: works.WorkRecord) -> bool:
    return work.chapters_incomplete is None or work.chapters_incomplete == 1


def _apply_extraction(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
    html: str,
    page_url: str,
) -> works.WorkRecord:
    extraction = extract_chapter_links(html, page_url)
    if not extraction.chapters:
        works.set_chapters_incomplete(conn, work.id, 0 if not extraction.incomplete else 1)
        refreshed = works.get(conn, work.id)
        return refreshed if refreshed is not None else work

    works.merge_chapters(
        conn,
        work.id,
        [works.NewChapter(title=link.title, source_url=link.url) for link in extraction.chapters],
    )
    works.set_chapters_incomplete(conn, work.id, 1 if extraction.incomplete else 0)
    current = works.get(conn, work.id)
    if current is None:
        return work
    return ensure_titles(conn, providers, current, html=html)


def open_work(conn: sqlite3.Connection, providers: Providers, raw_url: str) -> OpenedWork:
    source_url = normalize_url(raw_url)

    existing = works.find_by_url(conn, source_url)
    if existing is not None:
        html: str | None = None
        if _should_refetch_chapters(existing) or existing.source_title is None:
            try:
                html = providers.fetch.fetch(source_url).html
            except FetchError:
                html = None
        if html is not None and _should_refetch_chapters(existing):
            filled = _apply_extraction(conn, providers, existing, html, source_url)
        else:
            filled = ensure_titles(conn, providers, existing, html=html)
        conn.commit()
        return OpenedWork(work=filled, already_existed=True)

    try:
        page = providers.fetch.fetch(source_url)
    except FetchError as exc:
        raise PageUnreachable(source_url) from exc

    extraction = extract_chapter_links(page.html, page.url)
    if not extraction.chapters:
        raise NoChapters(source_url)

    try:
        created = works.create(
            conn,
            source_url,
            [works.NewChapter(title=link.title, source_url=link.url) for link in extraction.chapters],
            chapters_incomplete=1 if extraction.incomplete else 0,
        )
        filled = ensure_titles(conn, providers, created, html=page.html)
        conn.commit()
    except sqlite3.IntegrityError:
        # Another request opened the same address while this page was being read.
        conn.rollback()
        existing = works.find_by_url(conn, source_url)
        if existing is None:
            raise
        filled = _apply_extraction(conn, providers, existing, page.html, page.url)
        conn.commit()
        return OpenedWork(work=filled, already_existed=True)
    return OpenedWork(work=filled, already_existed=False)


def get_work(conn: sqlite3.Connection, providers: Providers, work_id: str) -> works.WorkRecord | None:
    """Load a work and best-effort fill missing titles."""
    record = works.get(conn, work_id)
    if record is None:
        return None
    filled = ensure_titles(conn, providers, record)
    conn.commit()
    return filled


def refresh_chapters_if_incomplete(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
) -> works.WorkRecord:
    """Refetch ``source_url`` and merge when ``chapters_incomplete`` is null or 1."""
    if not _should_refetch_chapters(work):
        return work
    try:
        html = providers.fetch.fetch(work.source_url).html
    except FetchError:
        return work
    return _apply_extraction(conn, providers, work, html, work.source_url)


def merge_fetched_chapters(
    conn: sqlite3.Connection,
    providers: Providers,
    work: works.WorkRecord,
    html: str,
    page_url: str,
) -> works.WorkRecord:
    """Merge chapters from an already-fetched page into an existing work."""
    return _apply_extraction(conn, providers, work, html, page_url)
