"""Persistence for ReaderPreference: a single row, theme ``light`` or ``night``.

The row has ``id = 1`` and ``init_db`` seeds it with ``light``. Both functions
still tolerate a missing row, so a manually emptied table heals itself.
Functions do not commit; the caller owns the transaction.
"""

import sqlite3

THEMES = ("light", "night")
DEFAULT_THEME = "light"


def get_theme(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT theme FROM reader_preference WHERE id = 1").fetchone()
    return row["theme"] if row is not None else DEFAULT_THEME


def set_theme(conn: sqlite3.Connection, theme: str) -> str:
    """Store the theme in the single row. Raises ``ValueError`` for an unknown theme."""
    if theme not in THEMES:
        raise ValueError(f"unknown theme: {theme!r}")
    conn.execute(
        "INSERT INTO reader_preference (id, theme) VALUES (1, ?) "
        "ON CONFLICT (id) DO UPDATE SET theme = excluded.theme",
        (theme,),
    )
    return theme
