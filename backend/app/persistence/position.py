"""Persistence for ReadingPosition: one row per work.

The row holds the chapter and the paragraph where the reader stopped. The
paragraph index is limited to the last stored paragraph of that chapter's
Reading; a chapter with no Reading yet keeps index 0.

Functions do not commit. The caller decides where the transaction ends.
"""

import sqlite3
from dataclasses import dataclass

from app.persistence import reading as reading_store


@dataclass(frozen=True)
class PositionRecord:
    work_id: str
    chapter_id: str
    paragraph_index: int


class ChapterNotInWork(Exception):
    """The chapter does not exist or belongs to another work."""


def _limit(conn: sqlite3.Connection, chapter_id: str, paragraph_index: int) -> int:
    stored = reading_store.get_reading(conn, chapter_id)
    last = max(len(stored.paragraphs) - 1, 0) if stored is not None else 0
    return min(max(paragraph_index, 0), last)


def get(conn: sqlite3.Connection, work_id: str) -> PositionRecord | None:
    row = conn.execute(
        "SELECT work_id, chapter_id, paragraph_index FROM reading_position WHERE work_id = ?",
        (work_id,),
    ).fetchone()
    if row is None:
        return None
    return PositionRecord(
        work_id=row["work_id"],
        chapter_id=row["chapter_id"],
        paragraph_index=row["paragraph_index"],
    )


def save(
    conn: sqlite3.Connection, work_id: str, chapter_id: str, paragraph_index: int
) -> PositionRecord:
    """Replace the work's position. Raises ``ChapterNotInWork`` for a foreign chapter."""
    owned = conn.execute(
        "SELECT 1 FROM chapter WHERE id = ? AND work_id = ?", (chapter_id, work_id)
    ).fetchone()
    if owned is None:
        raise ChapterNotInWork(chapter_id)
    limited = _limit(conn, chapter_id, paragraph_index)
    conn.execute(
        "INSERT INTO reading_position (work_id, chapter_id, paragraph_index) VALUES (?, ?, ?)"
        " ON CONFLICT(work_id) DO UPDATE SET"
        " chapter_id = excluded.chapter_id,"
        " paragraph_index = excluded.paragraph_index",
        (work_id, chapter_id, limited),
    )
    return PositionRecord(work_id=work_id, chapter_id=chapter_id, paragraph_index=limited)
