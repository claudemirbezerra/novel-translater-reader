"""Persistence for Discovery, its candidates, the selection, and the sites.

Functions do not commit. The caller decides where a transaction ends, so the
title can be kept even when the search that follows it fails.
"""

import sqlite3
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from dataclasses import dataclass, field

OUTCOMES = ("single", "ambiguous", "unrecognized", "no_published_title", "empty_title")
MAX_SITES = 10


@dataclass(frozen=True)
class Candidate:
    id: str
    original_title: str


@dataclass(frozen=True)
class Site:
    rank: int
    title: str
    url: str
    snippet: str | None = None


@dataclass
class DiscoveryRecord:
    id: str
    typed_title: str
    target_language: str | None
    outcome: str
    prompt_version: str | None
    candidates: list[Candidate] = field(default_factory=list)
    selected_candidate_id: str | None = None
    # True once `{original title} novel` finished and sites were stored.
    searched: bool = False
    sites: list[Site] = field(default_factory=list)


def _new_id() -> str:
    return uuid.uuid4().hex


def create(
    conn: sqlite3.Connection,
    *,
    typed_title: str,
    target_language: str | None,
    outcome: str,
    prompt_version: str | None,
    candidate_titles: Sequence[str] = (),
) -> DiscoveryRecord:
    """Create a discovery. ``target_language`` and ``prompt_version`` may be null."""
    discovery_id = _new_id()
    conn.execute(
        "INSERT INTO discovery (id, typed_title, target_language, outcome, prompt_version)"
        " VALUES (?, ?, ?, ?, ?)",
        (discovery_id, typed_title, target_language, outcome, prompt_version),
    )
    candidates = []
    for title in candidate_titles:
        candidate = Candidate(id=_new_id(), original_title=title)
        conn.execute(
            "INSERT INTO discovery_candidate (id, discovery_id, original_title) VALUES (?, ?, ?)",
            (candidate.id, discovery_id, candidate.original_title),
        )
        candidates.append(candidate)
    return DiscoveryRecord(
        id=discovery_id,
        typed_title=typed_title,
        target_language=target_language,
        outcome=outcome,
        prompt_version=prompt_version,
        candidates=candidates,
    )


def get(conn: sqlite3.Connection, discovery_id: str) -> DiscoveryRecord | None:
    row = conn.execute("SELECT * FROM discovery WHERE id = ?", (discovery_id,)).fetchone()
    if row is None:
        return None
    candidates = [
        Candidate(id=r["id"], original_title=r["original_title"])
        for r in conn.execute(
            "SELECT id, original_title FROM discovery_candidate WHERE discovery_id = ?"
            " ORDER BY rowid",
            (discovery_id,),
        )
    ]
    selection = conn.execute(
        "SELECT candidate_id, searched_at FROM discovery_selection WHERE discovery_id = ?",
        (discovery_id,),
    ).fetchone()
    sites = [
        Site(rank=r["rank"], title=r["title"], url=r["url"], snippet=r["snippet"])
        for r in conn.execute(
            "SELECT rank, title, url, snippet FROM discovery_site WHERE discovery_id = ?"
            " ORDER BY rank",
            (discovery_id,),
        )
    ]
    return DiscoveryRecord(
        id=row["id"],
        typed_title=row["typed_title"],
        target_language=row["target_language"],
        outcome=row["outcome"],
        prompt_version=row["prompt_version"],
        candidates=candidates,
        selected_candidate_id=selection["candidate_id"] if selection else None,
        searched=bool(selection and selection["searched_at"]),
        sites=sites,
    )


def set_selection(conn: sqlite3.Connection, discovery_id: str, candidate_id: str) -> None:
    """Record the one choice of this discovery. A new choice drops the old sites
    and the mark that its search finished."""
    conn.execute("DELETE FROM discovery_site WHERE discovery_id = ?", (discovery_id,))
    conn.execute("DELETE FROM discovery_selection WHERE discovery_id = ?", (discovery_id,))
    conn.execute(
        "INSERT INTO discovery_selection (discovery_id, candidate_id) VALUES (?, ?)",
        (discovery_id, candidate_id),
    )


def replace_sites(
    conn: sqlite3.Connection,
    discovery_id: str,
    candidate_id: str,
    sites: Sequence[tuple[str, str, str | None]],
) -> bool:
    """Store up to ten (title, url, snippet) rows, ranked in the order given.

    Call this only after a successful ``{original title} novel`` search: it
    also sets ``searched_at``. A failed site search must leave ``searched_at``
    null so the button can retry. The write applies only while
    ``candidate_id`` is still the chosen one. Otherwise another selection came
    in during the search, and nothing is written: returns False.

    The first statement is the guarded UPDATE, so the check and the write are
    one SQLite write transaction and cannot interleave with another selection.
    """
    marked = conn.execute(
        "UPDATE discovery_selection SET searched_at = ?"
        " WHERE discovery_id = ? AND candidate_id = ?",
        (datetime.now(timezone.utc).isoformat(), discovery_id, candidate_id),
    )
    if marked.rowcount == 0:
        return False
    conn.execute("DELETE FROM discovery_site WHERE discovery_id = ?", (discovery_id,))
    for rank, (title, url, snippet) in enumerate(sites[:MAX_SITES], start=1):
        conn.execute(
            "INSERT INTO discovery_site (discovery_id, rank, title, url, snippet)"
            " VALUES (?, ?, ?, ?, ?)",
            (discovery_id, rank, title, url, snippet),
        )
    return True


def remove_candidate(conn: sqlite3.Connection, discovery_id: str, candidate_id: str) -> bool:
    """Drop a candidate the search could not confirm, but only while it is still the chosen one.

    A verdict from a search that finished after the choice moved on does not
    describe the current choice, so nothing is removed and the result is False.
    Removing the chosen candidate also removes its selection (foreign key
    cascade) and its sites. The first statement is the guarded DELETE of the
    sites, so the check and the removal are one SQLite write transaction.
    """
    conn.execute(
        "DELETE FROM discovery_site WHERE discovery_id = ?"
        " AND EXISTS (SELECT 1 FROM discovery_selection"
        " WHERE discovery_id = ? AND candidate_id = ?)",
        (discovery_id, discovery_id, candidate_id),
    )
    removed = conn.execute(
        "DELETE FROM discovery_candidate WHERE id = ? AND discovery_id = ?"
        " AND EXISTS (SELECT 1 FROM discovery_selection"
        " WHERE discovery_id = ? AND candidate_id = ?)",
        (candidate_id, discovery_id, discovery_id, candidate_id),
    )
    return removed.rowcount == 1


def claim_selection(conn: sqlite3.Connection, discovery_id: str, candidate_id: str) -> bool:
    """Choose a candidate only if nothing is chosen yet. False when another choice came first."""
    inserted = conn.execute(
        "INSERT INTO discovery_selection (discovery_id, candidate_id)"
        " SELECT ?, ? WHERE NOT EXISTS"
        " (SELECT 1 FROM discovery_selection WHERE discovery_id = ?)",
        (discovery_id, candidate_id, discovery_id),
    )
    return inserted.rowcount == 1


def set_outcome(conn: sqlite3.Connection, discovery_id: str, outcome: str) -> None:
    conn.execute("UPDATE discovery SET outcome = ? WHERE id = ?", (outcome, discovery_id))
