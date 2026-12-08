"""Persistence for Work and Chapter.

A work is one row per ``source_url``; its chapters keep the order in which the
links appeared on the page (``order_index`` from 0, unique inside the work).

``source_title`` / ``title_pt`` on the work and ``title_pt`` on each chapter are
nullable. ``chapter.title`` stays the source-link text.
``chapters_incomplete`` is null until evaluated, then 0 or 1.

Functions do not commit. ``create`` inserts the work and every chapter in the
caller's transaction, so a failure leaves no work behind.
"""

import sqlite3
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class NewChapter:
    title: str
    source_url: str


@dataclass(frozen=True)
class ChapterRecord:
    id: str
    title: str
    order_index: int
    source_url: str
    title_pt: str | None = None


@dataclass(frozen=True)
class WorkSummaryRecord:
    id: str
    source_url: str
    source_title: str | None = None
    title_pt: str | None = None


@dataclass
class WorkRecord:
    id: str
    source_url: str
    created_at: str
    source_title: str | None = None
    title_pt: str | None = None
    chapters_incomplete: int | None = None
    chapters: list[ChapterRecord] = field(default_factory=list)


def _new_id() -> str:
    return uuid.uuid4().hex


def create(
    conn: sqlite3.Connection,
    source_url: str,
    chapters: Sequence[NewChapter],
    *,
    chapters_incomplete: int | None = None,
) -> WorkRecord:
    """Insert a work and its chapters. Raises ``sqlite3.IntegrityError`` if the URL exists."""
    work = WorkRecord(
        id=_new_id(),
        source_url=source_url,
        created_at=datetime.now(timezone.utc).isoformat(),
        chapters_incomplete=chapters_incomplete,
    )
    conn.execute(
        "INSERT INTO work (id, source_url, created_at, source_title, title_pt, chapters_incomplete)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (
            work.id,
            work.source_url,
            work.created_at,
            work.source_title,
            work.title_pt,
            work.chapters_incomplete,
        ),
    )
    for order_index, new in enumerate(chapters):
        record = ChapterRecord(
            id=_new_id(),
            title=new.title,
            order_index=order_index,
            source_url=new.source_url,
        )
        conn.execute(
            "INSERT INTO chapter (id, work_id, source_url, title, title_pt, order_index)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                record.id,
                work.id,
                record.source_url,
                record.title,
                record.title_pt,
                record.order_index,
            ),
        )
        work.chapters.append(record)
    return work


def update_work_titles(
    conn: sqlite3.Connection,
    work_id: str,
    *,
    source_title: str | None = None,
    title_pt: str | None = None,
) -> None:
    """Persist extracted / translated work titles. Pass only the fields to set."""
    conn.execute(
        "UPDATE work SET source_title = COALESCE(?, source_title), title_pt = COALESCE(?, title_pt)"
        " WHERE id = ?",
        (source_title, title_pt, work_id),
    )


def set_chapters_incomplete(
    conn: sqlite3.Connection, work_id: str, chapters_incomplete: int
) -> None:
    """Store 0 (complete) or 1 (page declared a larger total)."""
    conn.execute(
        "UPDATE work SET chapters_incomplete = ? WHERE id = ?",
        (chapters_incomplete, work_id),
    )


def update_chapter_title_pt(conn: sqlite3.Connection, chapter_id: str, title_pt: str | None) -> None:
    """Persist a chapter's Portuguese title (null clears it)."""
    conn.execute("UPDATE chapter SET title_pt = ? WHERE id = ?", (title_pt, chapter_id))


def merge_chapters(
    conn: sqlite3.Connection, work_id: str, chapters: Sequence[NewChapter]
) -> list[ChapterRecord]:
    """Insert missing chapter URLs and rewrite ``order_index`` to page order.

    Existing rows are kept (including ``title_pt``). Chapters not present in
    ``chapters`` are not deleted; they move after the page order.
    """
    # Temporary high indexes avoid UNIQUE collisions; schema forbids negatives.
    temp_base = 1_000_000
    existing = {c.source_url: c for c in _chapters(conn, work_id)}
    current = list(existing.values())
    for index, chapter in enumerate(current):
        conn.execute(
            "UPDATE chapter SET order_index = ? WHERE id = ?",
            (temp_base + index, chapter.id),
        )

    order = 0
    seen: set[str] = set()
    for new in chapters:
        seen.add(new.source_url)
        known = existing.get(new.source_url)
        if known is not None:
            conn.execute(
                "UPDATE chapter SET title = ?, order_index = ? WHERE id = ?",
                (new.title, order, known.id),
            )
        else:
            chapter_id = _new_id()
            conn.execute(
                "INSERT INTO chapter (id, work_id, source_url, title, title_pt, order_index)"
                " VALUES (?, ?, ?, ?, NULL, ?)",
                (chapter_id, work_id, new.source_url, new.title, order),
            )
        order += 1

    for chapter in current:
        if chapter.source_url in seen:
            continue
        conn.execute(
            "UPDATE chapter SET order_index = ? WHERE id = ?",
            (order, chapter.id),
        )
        order += 1

    return _chapters(conn, work_id)


def _chapters(conn: sqlite3.Connection, work_id: str) -> list[ChapterRecord]:
    rows = conn.execute(
        "SELECT id, title, title_pt, order_index, source_url FROM chapter"
        " WHERE work_id = ? ORDER BY order_index",
        (work_id,),
    ).fetchall()
    return [
        ChapterRecord(
            id=r["id"],
            title=r["title"],
            title_pt=r["title_pt"],
            order_index=r["order_index"],
            source_url=r["source_url"],
        )
        for r in rows
    ]


def _work(conn: sqlite3.Connection, row: sqlite3.Row | None) -> WorkRecord | None:
    if row is None:
        return None
    incomplete = row["chapters_incomplete"] if "chapters_incomplete" in row.keys() else None
    return WorkRecord(
        id=row["id"],
        source_url=row["source_url"],
        created_at=row["created_at"],
        source_title=row["source_title"],
        title_pt=row["title_pt"],
        chapters_incomplete=incomplete,
        chapters=_chapters(conn, row["id"]),
    )


def get(conn: sqlite3.Connection, work_id: str) -> WorkRecord | None:
    row = conn.execute("SELECT * FROM work WHERE id = ?", (work_id,)).fetchone()
    return _work(conn, row)


def find_by_url(conn: sqlite3.Connection, source_url: str) -> WorkRecord | None:
    row = conn.execute("SELECT * FROM work WHERE source_url = ?", (source_url,)).fetchone()
    return _work(conn, row)


def list_all(conn: sqlite3.Connection) -> list[WorkSummaryRecord]:
    """The shelf, most recently opened first."""
    rows = conn.execute(
        "SELECT id, source_url, source_title, title_pt FROM work"
        " ORDER BY created_at DESC, rowid DESC"
    ).fetchall()
    return [
        WorkSummaryRecord(
            id=r["id"],
            source_url=r["source_url"],
            source_title=r["source_title"],
            title_pt=r["title_pt"],
        )
        for r in rows
    ]
