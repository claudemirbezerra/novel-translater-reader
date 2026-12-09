"""Persistence for ReaderPreference: one row — theme and chapter list order.

The row has ``id = 1`` and ``init_db`` seeds it with ``light`` / ``source``.
Both getters tolerate a missing row so a manually emptied table heals itself.
Functions do not commit; the caller owns the transaction.
"""

import sqlite3

THEMES = ("light", "night")
DEFAULT_THEME = "light"

CHAPTER_SORTS = ("source", "reversed")
DEFAULT_CHAPTER_SORT = "source"


def get_theme(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT theme FROM reader_preference WHERE id = 1").fetchone()
    return row["theme"] if row is not None else DEFAULT_THEME


def get_chapter_sort(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT chapter_sort FROM reader_preference WHERE id = 1"
    ).fetchone()
    if row is None:
        return DEFAULT_CHAPTER_SORT
    value = row["chapter_sort"]
    return value if value in CHAPTER_SORTS else DEFAULT_CHAPTER_SORT


def set_theme(conn: sqlite3.Connection, theme: str) -> str:
    """Store the theme in the single row. Raises ``ValueError`` for an unknown theme."""
    if theme not in THEMES:
        raise ValueError(f"unknown theme: {theme!r}")
    conn.execute(
        "INSERT INTO reader_preference (id, theme, chapter_sort) VALUES (1, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET theme = excluded.theme",
        (theme, DEFAULT_CHAPTER_SORT),
    )
    return theme


def set_preferences(
    conn: sqlite3.Connection, *, theme: str, chapter_sort: str
) -> tuple[str, str]:
    """Store theme and chapter_sort. Raises ``ValueError`` for unknown values."""
    if theme not in THEMES:
        raise ValueError(f"unknown theme: {theme!r}")
    if chapter_sort not in CHAPTER_SORTS:
        raise ValueError(f"unknown chapter_sort: {chapter_sort!r}")
    conn.execute(
        "INSERT INTO reader_preference (id, theme, chapter_sort) VALUES (1, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET "
        "theme = excluded.theme, chapter_sort = excluded.chapter_sort",
        (theme, chapter_sort),
    )
    return theme, chapter_sort
