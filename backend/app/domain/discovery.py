"""Discovery flow: recover the published original name from organic search.

Create runs only ``{title} original name``. Selection only records the choice.
Site search (``{original} novel``) is a separate step.
"""

import sqlite3
import threading
from dataclasses import dataclass

from app.deps import Providers
from app.domain.original_name import extract_original_titles
from app.domain.title_identify import normalize_title
from app.persistence import discovery as store
from app.providers.ports import SearchError

SEARCH_FAILED_MESSAGE = "Não foi possível buscar os sites agora. Tente de novo em instantes."


class DiscoveryNotFound(Exception):
    pass


class SelectionConflict(Exception):
    pass


@dataclass
class DiscoveryResult:
    record: store.DiscoveryRecord
    search_error: str | None = None
    notice: str | None = None


def _reload(conn: sqlite3.Connection, discovery_id: str) -> store.DiscoveryRecord:
    record = store.get(conn, discovery_id)
    assert record is not None
    return record


def create_discovery(
    conn: sqlite3.Connection, providers: Providers, typed_title: str
) -> DiscoveryResult:
    """Search for the published original name. Never calls the LLM or site search."""
    normalized = normalize_title(typed_title)
    if not normalized:
        record = store.create(
            conn,
            typed_title="",
            target_language=None,
            outcome="empty_title",
            prompt_version=None,
        )
        conn.commit()
        return DiscoveryResult(_reload(conn, record.id))

    try:
        results = providers.search.search(f"{normalized} original name", limit=10)
    except SearchError:
        record = store.create(
            conn,
            typed_title=normalized,
            target_language=None,
            outcome="unrecognized",
            prompt_version=None,
        )
        conn.commit()
        return DiscoveryResult(_reload(conn, record.id), search_error=SEARCH_FAILED_MESSAGE)

    titles = extract_original_titles(normalized, results)
    if not titles:
        outcome = "no_published_title"
    elif len(titles) == 1:
        outcome = "single"
    else:
        outcome = "ambiguous"

    record = store.create(
        conn,
        typed_title=normalized,
        target_language=None,
        outcome=outcome,
        prompt_version=None,
        candidate_titles=titles,
    )
    if outcome == "single":
        store.set_selection(conn, record.id, record.candidates[0].id)
    conn.commit()
    return DiscoveryResult(_reload(conn, record.id))


_discovery_locks: dict[str, threading.RLock] = {}
_discovery_locks_guard = threading.Lock()


def _lock_for(discovery_id: str) -> threading.RLock:
    with _discovery_locks_guard:
        return _discovery_locks.setdefault(discovery_id, threading.RLock())


def select_candidate(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str, candidate_id: str
) -> DiscoveryResult:
    """Choose a candidate when the outcome is ambiguous. Does not search sites."""
    del providers  # sites use search_sites
    with _lock_for(discovery_id):
        return _select_candidate(conn, discovery_id, candidate_id)


def _select_candidate(
    conn: sqlite3.Connection, discovery_id: str, candidate_id: str
) -> DiscoveryResult:
    record = store.get(conn, discovery_id)
    if record is None:
        raise DiscoveryNotFound(discovery_id)
    if record.outcome != "ambiguous":
        raise SelectionConflict("discovery is not ambiguous")
    if candidate_id not in {c.id for c in record.candidates}:
        raise SelectionConflict("candidate does not belong to this discovery")

    if record.selected_candidate_id == candidate_id:
        return DiscoveryResult(record)

    store.set_selection(conn, discovery_id, candidate_id)
    conn.commit()
    return DiscoveryResult(_reload(conn, discovery_id))


def _dedupe_sites(
    results: list,
) -> list[tuple[str, str, str | None]]:
    """Keep the first ten organic results' order; drop a later duplicate URL."""
    seen: set[str] = set()
    sites: list[tuple[str, str, str | None]] = []
    for result in results[: store.MAX_SITES]:
        if result.url in seen:
            continue
        seen.add(result.url)
        sites.append((result.title, result.url, result.snippet))
    return sites


def search_sites(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str
) -> DiscoveryResult:
    """Search ``{confirmed original title} novel`` for the selected candidate."""
    with _lock_for(discovery_id):
        return _search_sites(conn, providers, discovery_id)


def _search_sites(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str
) -> DiscoveryResult:
    record = store.get(conn, discovery_id)
    if record is None:
        raise DiscoveryNotFound(discovery_id)
    if record.selected_candidate_id is None:
        raise SelectionConflict("no confirmed candidate")
    chosen = next(
        (c for c in record.candidates if c.id == record.selected_candidate_id),
        None,
    )
    if chosen is None:
        raise SelectionConflict("no confirmed candidate")

    if record.searched:
        return DiscoveryResult(record)

    try:
        results = providers.search.search(
            f"{chosen.original_title} novel", limit=store.MAX_SITES
        )
    except SearchError:
        return DiscoveryResult(record, search_error=SEARCH_FAILED_MESSAGE)

    store.replace_sites(conn, discovery_id, chosen.id, _dedupe_sites(results))
    conn.commit()
    return DiscoveryResult(_reload(conn, discovery_id))
