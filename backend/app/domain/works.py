"""Open a work from an address: validate, fetch that one page, list its chapters.

A work exists only when the page was reached and lists a sequence of chapters.
Nothing is written before then, so a failure leaves no phantom work on the shelf.
"""

import sqlite3
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from app.deps import Providers
from app.domain.chapters import extract_chapter_links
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


def open_work(conn: sqlite3.Connection, providers: Providers, raw_url: str) -> OpenedWork:
    source_url = normalize_url(raw_url)

    existing = works.find_by_url(conn, source_url)
    if existing is not None:
        return OpenedWork(work=existing, already_existed=True)

    try:
        page = providers.fetch.fetch(source_url)
    except FetchError as exc:
        raise PageUnreachable(source_url) from exc

    links = extract_chapter_links(page.html, page.url)
    if not links:
        raise NoChapters(source_url)

    try:
        created = works.create(
            conn,
            source_url,
            [works.NewChapter(title=link.title, source_url=link.url) for link in links],
        )
        conn.commit()
    except sqlite3.IntegrityError:
        # Another request opened the same address while this page was being read.
        conn.rollback()
        existing = works.find_by_url(conn, source_url)
        if existing is None:
            raise
        return OpenedWork(work=existing, already_existed=True)
    return OpenedWork(work=created, already_existed=False)
