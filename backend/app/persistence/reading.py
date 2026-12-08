"""Persistence for ChapterSource, Reading, and GlossaryEntry.

Paragraphs are stored as a JSON array of strings, split on blank lines in the
domain. ``source_form`` maps to one ``portuguese_form`` per work.
``original_shown`` is true only after the first occurrence was displayed.

Functions do not commit. The caller decides where the transaction ends.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class ChapterSourceRecord:
    chapter_id: str
    text: str
    content_hash: str
    is_portuguese: bool
    fetched_at: str


@dataclass(frozen=True)
class ReadingRecord:
    chapter_id: str
    paragraphs: list[str]
    prompt_version: str | None
    source_hash: str
    created_at: str


@dataclass(frozen=True)
class GlossaryEntryRecord:
    work_id: str
    source_form: str
    portuguese_form: str
    original_shown: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def upsert_source(
    conn: sqlite3.Connection,
    *,
    chapter_id: str,
    text: str,
    content_hash: str,
    is_portuguese: bool,
) -> ChapterSourceRecord:
    fetched_at = _now()
    conn.execute(
        "INSERT INTO chapter_source (chapter_id, text, content_hash, is_portuguese, fetched_at)"
        " VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(chapter_id) DO UPDATE SET"
        " text = excluded.text,"
        " content_hash = excluded.content_hash,"
        " is_portuguese = excluded.is_portuguese,"
        " fetched_at = excluded.fetched_at",
        (chapter_id, text, content_hash, 1 if is_portuguese else 0, fetched_at),
    )
    return ChapterSourceRecord(
        chapter_id=chapter_id,
        text=text,
        content_hash=content_hash,
        is_portuguese=is_portuguese,
        fetched_at=fetched_at,
    )


def get_source(conn: sqlite3.Connection, chapter_id: str) -> ChapterSourceRecord | None:
    row = conn.execute(
        "SELECT chapter_id, text, content_hash, is_portuguese, fetched_at"
        " FROM chapter_source WHERE chapter_id = ?",
        (chapter_id,),
    ).fetchone()
    if row is None:
        return None
    return ChapterSourceRecord(
        chapter_id=row["chapter_id"],
        text=row["text"],
        content_hash=row["content_hash"],
        is_portuguese=bool(row["is_portuguese"]),
        fetched_at=row["fetched_at"],
    )


def upsert_reading(
    conn: sqlite3.Connection,
    *,
    chapter_id: str,
    paragraphs: list[str],
    prompt_version: str | None,
    source_hash: str,
) -> ReadingRecord:
    created_at = _now()
    payload = json.dumps(paragraphs, ensure_ascii=False)
    conn.execute(
        "INSERT INTO reading (chapter_id, paragraphs, prompt_version, source_hash, created_at)"
        " VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(chapter_id) DO UPDATE SET"
        " paragraphs = excluded.paragraphs,"
        " prompt_version = excluded.prompt_version,"
        " source_hash = excluded.source_hash,"
        " created_at = excluded.created_at",
        (chapter_id, payload, prompt_version, source_hash, created_at),
    )
    # A shorter reading must not leave the saved point past its last paragraph.
    conn.execute(
        "UPDATE reading_position SET paragraph_index = ?"
        " WHERE chapter_id = ? AND paragraph_index > ?",
        (max(len(paragraphs) - 1, 0), chapter_id, max(len(paragraphs) - 1, 0)),
    )
    return ReadingRecord(
        chapter_id=chapter_id,
        paragraphs=list(paragraphs),
        prompt_version=prompt_version,
        source_hash=source_hash,
        created_at=created_at,
    )


def get_reading(conn: sqlite3.Connection, chapter_id: str) -> ReadingRecord | None:
    row = conn.execute(
        "SELECT chapter_id, paragraphs, prompt_version, source_hash, created_at"
        " FROM reading WHERE chapter_id = ?",
        (chapter_id,),
    ).fetchone()
    if row is None:
        return None
    paragraphs = json.loads(row["paragraphs"])
    if not isinstance(paragraphs, list) or not all(isinstance(p, str) for p in paragraphs):
        raise ValueError("stored reading.paragraphs is not a list of strings")
    return ReadingRecord(
        chapter_id=row["chapter_id"],
        paragraphs=paragraphs,
        prompt_version=row["prompt_version"],
        source_hash=row["source_hash"],
        created_at=row["created_at"],
    )


def list_glossary(conn: sqlite3.Connection, work_id: str) -> list[GlossaryEntryRecord]:
    rows = conn.execute(
        "SELECT work_id, source_form, portuguese_form, original_shown"
        " FROM glossary_entry WHERE work_id = ? ORDER BY source_form",
        (work_id,),
    ).fetchall()
    return [
        GlossaryEntryRecord(
            work_id=r["work_id"],
            source_form=r["source_form"],
            portuguese_form=r["portuguese_form"],
            original_shown=bool(r["original_shown"]),
        )
        for r in rows
    ]


def apply_glossary_updates(
    conn: sqlite3.Connection,
    work_id: str,
    updates: list[GlossaryEntryRecord] | list[tuple[str, str, bool]],
) -> None:
    """Insert or update glossary rows. Never changes an existing portuguese_form.

    Conflicting ``portuguese_form`` values are ignored so a soft model that
    reinvents a name cannot fail the whole chapter. ``original_shown`` may
    still flip to true.
    """
    for item in updates:
        if isinstance(item, GlossaryEntryRecord):
            source_form = item.source_form
            portuguese_form = item.portuguese_form
            original_shown = item.original_shown
        else:
            source_form, portuguese_form, original_shown = item
        existing = conn.execute(
            "SELECT portuguese_form, original_shown FROM glossary_entry"
            " WHERE work_id = ? AND source_form = ?",
            (work_id, source_form),
        ).fetchone()
        if existing is None:
            conn.execute(
                "INSERT INTO glossary_entry"
                " (work_id, source_form, portuguese_form, original_shown)"
                " VALUES (?, ?, ?, ?)",
                (work_id, source_form, portuguese_form, 1 if original_shown else 0),
            )
            continue
        # Soft models often reinvent a stored Portuguese form across batches.
        # Keep the stored form; still allow original_shown to flip to true.
        if original_shown and not existing["original_shown"]:
            conn.execute(
                "UPDATE glossary_entry SET original_shown = 1"
                " WHERE work_id = ? AND source_form = ?",
                (work_id, source_form),
            )
