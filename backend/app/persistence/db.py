"""SQLite connection and schema bootstrap."""

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection with rows as mappings and foreign keys enforced."""
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS never alters a table, so add new columns here."""
    selection_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(discovery_selection)")
    }
    if "searched_at" not in selection_columns:
        conn.execute("ALTER TABLE discovery_selection ADD COLUMN searched_at TEXT")

    work_columns = {row["name"] for row in conn.execute("PRAGMA table_info(work)")}
    if "source_title" not in work_columns:
        conn.execute("ALTER TABLE work ADD COLUMN source_title TEXT")
    if "title_pt" not in work_columns:
        conn.execute("ALTER TABLE work ADD COLUMN title_pt TEXT")

    chapter_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chapter)")}
    if "title_pt" not in chapter_columns:
        conn.execute("ALTER TABLE chapter ADD COLUMN title_pt TEXT")


def init_db(path: str | Path) -> None:
    """Create the database file, its folder, and every table if missing."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        _add_missing_columns(conn)
        conn.commit()
    finally:
        conn.close()
