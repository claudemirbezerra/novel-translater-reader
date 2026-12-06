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
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(discovery_selection)")}
    if "searched_at" not in columns:
        conn.execute("ALTER TABLE discovery_selection ADD COLUMN searched_at TEXT")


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
