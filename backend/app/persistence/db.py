"""SQLite connection and schema bootstrap."""

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Exact fragment from pre-004 discovery DDL. When present, the four discovery
# tables are dropped and recreated so target_language may be null.
_OLD_DISCOVERY_LANGUAGE = (
    "target_language TEXT NOT NULL CHECK (target_language IN ('ja', 'ko'))"
)


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection with rows as mappings and foreign keys enforced."""
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _discovery_needs_language_rebuild(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'discovery'"
    ).fetchone()
    if row is None or row["sql"] is None:
        return False
    return _OLD_DISCOVERY_LANGUAGE in row["sql"]


def _rebuild_discovery_tables(conn: sqlite3.Connection) -> None:
    """Drop and recreate only the discovery family. Does not touch work/chapter."""
    conn.executescript(
        """
        DROP TABLE IF EXISTS discovery_site;
        DROP TABLE IF EXISTS discovery_selection;
        DROP TABLE IF EXISTS discovery_candidate;
        DROP TABLE IF EXISTS discovery;
        """
    )
    # CREATE IF NOT EXISTS now builds the nullable-language definition.
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    """CREATE TABLE IF NOT EXISTS never alters a table, so add new columns here."""
    if _discovery_needs_language_rebuild(conn):
        _rebuild_discovery_tables(conn)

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
    if "chapters_incomplete" not in work_columns:
        conn.execute("ALTER TABLE work ADD COLUMN chapters_incomplete INTEGER")

    chapter_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chapter)")}
    if "title_pt" not in chapter_columns:
        conn.execute("ALTER TABLE chapter ADD COLUMN title_pt TEXT")

    preference_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(reader_preference)")
    }
    if "chapter_sort" not in preference_columns:
        conn.execute(
            "ALTER TABLE reader_preference ADD COLUMN chapter_sort TEXT NOT NULL DEFAULT 'source'"
        )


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
