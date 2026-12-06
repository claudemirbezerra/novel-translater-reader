"""Discovery flow: identify the title, then search the sites of the chosen novel.

A discovery never creates a work and never opens a site it lists.
"""

import sqlite3
from dataclasses import dataclass

from app.deps import Providers
from app.domain.title_identify import identify_title, normalize_title
from app.persistence import discovery as store
from app.providers.ports import SearchError

SITE_LIMIT = store.MAX_SITES
SEARCH_FAILED_MESSAGE = "Não foi possível buscar os sites agora. Tente de novo em instantes."


class DiscoveryNotFound(Exception):
    pass


class SelectionConflict(Exception):
    pass


@dataclass
class DiscoveryResult:
    record: store.DiscoveryRecord
    search_error: str | None = None


def _search_sites(
    conn: sqlite3.Connection, providers: Providers, record: store.DiscoveryRecord, candidate_id: str
) -> str | None:
    """Search the chosen title and store the sites. Returns an error message or None."""
    chosen = next(c for c in record.candidates if c.id == candidate_id)
    try:
        results = providers.search.search(f"{chosen.original_title} novel", limit=SITE_LIMIT)
    except SearchError:
        return SEARCH_FAILED_MESSAGE
    store.replace_sites(
        conn, record.id, [(r.title, r.url, r.snippet) for r in results[:SITE_LIMIT]]
    )
    conn.commit()
    return None


def _reload(conn: sqlite3.Connection, discovery_id: str) -> store.DiscoveryRecord:
    record = store.get(conn, discovery_id)
    assert record is not None
    return record


def create_discovery(
    conn: sqlite3.Connection, providers: Providers, typed_title: str, target_language: str
) -> DiscoveryResult:
    """Identify the title. Raises ``IdentificationError`` and stores nothing on failure."""
    identification = identify_title(providers.llm, typed_title, target_language)
    record = store.create(
        conn,
        typed_title=normalize_title(typed_title),
        target_language=target_language,
        outcome=identification.outcome,
        prompt_version=identification.prompt_version,
        candidate_titles=identification.titles,
    )
    if identification.outcome == "single":
        store.set_selection(conn, record.id, record.candidates[0].id)
    # The title is kept even if the search below fails.
    conn.commit()

    error = None
    if identification.outcome == "single":
        error = _search_sites(conn, providers, record, record.candidates[0].id)
    return DiscoveryResult(_reload(conn, record.id), error)


def select_candidate(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str, candidate_id: str
) -> DiscoveryResult:
    record = store.get(conn, discovery_id)
    if record is None:
        raise DiscoveryNotFound(discovery_id)
    if record.outcome != "ambiguous":
        raise SelectionConflict("discovery is not ambiguous")
    if candidate_id not in {c.id for c in record.candidates}:
        raise SelectionConflict("candidate does not belong to this discovery")

    # The same choice again returns what is stored. Only a search that failed (or
    # never ran) is retried; a finished one with zero results is a valid answer.
    if record.selected_candidate_id == candidate_id and record.searched:
        return DiscoveryResult(record)

    store.set_selection(conn, discovery_id, candidate_id)
    conn.commit()
    error = _search_sites(conn, providers, record, candidate_id)
    return DiscoveryResult(_reload(conn, discovery_id), error)
