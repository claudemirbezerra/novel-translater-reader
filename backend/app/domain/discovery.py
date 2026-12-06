"""Discovery flow: identify the title, then search the sites of the chosen novel.

A model-made title is only accepted when organic search results name it in a
title or snippet. A discovery never creates a work and never opens a site it lists.
"""

import sqlite3
import threading
from dataclasses import dataclass

from app.deps import Providers
from app.domain.title_identify import identify_title, normalize_title
from app.domain.title_verify import title_confirmed
from app.persistence import discovery as store
from app.providers.ports import SearchError

SITE_LIMIT = store.MAX_SITES
SEARCH_FAILED_MESSAGE = "Não foi possível buscar os sites agora. Tente de novo em instantes."
NOTICE_UNCONFIRMED = (
    "O título não foi confirmado pelos resultados da busca e não será mostrado."
)


class DiscoveryNotFound(Exception):
    pass


class SelectionConflict(Exception):
    pass


@dataclass
class DiscoveryResult:
    record: store.DiscoveryRecord
    search_error: str | None = None
    notice: str | None = None


@dataclass
class _SearchStep:
    search_error: str | None = None
    notice: str | None = None


def _reload(conn: sqlite3.Connection, discovery_id: str) -> store.DiscoveryRecord:
    record = store.get(conn, discovery_id)
    assert record is not None
    return record


def _search_and_maybe_confirm(
    conn: sqlite3.Connection,
    providers: Providers,
    discovery_id: str,
    candidate_id: str,
) -> _SearchStep:
    """Search for the candidate and store sites only if the title is confirmed."""
    record = _reload(conn, discovery_id)
    chosen = next(c for c in record.candidates if c.id == candidate_id)
    try:
        results = providers.search.search(f"{chosen.original_title} novel", limit=SITE_LIMIT)
    except SearchError:
        return _SearchStep(search_error=SEARCH_FAILED_MESSAGE)

    if title_confirmed(chosen.original_title, results):
        # If the choice changed while this search ran, nothing is stored and the
        # caller reads back the current choice.
        store.replace_sites(
            conn,
            discovery_id,
            candidate_id,
            [(r.title, r.url, r.snippet) for r in results[:SITE_LIMIT]],
        )
        conn.commit()
        return _SearchStep()

    if not store.remove_candidate(conn, discovery_id, candidate_id):
        # The choice moved on while this search ran. The verdict is about a
        # title that is no longer chosen, so it is dropped; nothing is published.
        conn.commit()
        return _SearchStep()

    notice = NOTICE_UNCONFIRMED
    record = _reload(conn, discovery_id)
    if not record.candidates:
        store.set_outcome(conn, discovery_id, "no_published_title")
        conn.commit()
        return _SearchStep(notice=notice)

    if len(record.candidates) == 1:
        remaining = record.candidates[0]
        store.set_outcome(conn, discovery_id, "single")
        if not store.claim_selection(conn, discovery_id, remaining.id):
            # Another request chose a candidate meanwhile; its own search handles it.
            conn.commit()
            return _SearchStep(notice=notice)
        conn.commit()
        follow = _search_and_maybe_confirm(conn, providers, discovery_id, remaining.id)
        return _SearchStep(notice=notice, search_error=follow.search_error)

    store.set_outcome(conn, discovery_id, "ambiguous")
    conn.commit()
    return _SearchStep(notice=notice)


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
    conn.commit()

    step = _SearchStep()
    if identification.outcome == "single":
        step = _search_and_maybe_confirm(conn, providers, record.id, record.candidates[0].id)
    return DiscoveryResult(_reload(conn, record.id), step.search_error, step.notice)


_discovery_locks: dict[str, threading.RLock] = {}
_discovery_locks_guard = threading.Lock()


def _lock_for(discovery_id: str) -> threading.RLock:
    with _discovery_locks_guard:
        return _discovery_locks.setdefault(discovery_id, threading.RLock())


def select_candidate(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str, candidate_id: str
) -> DiscoveryResult:
    """Choose a candidate and search its sites.

    Choices for the same discovery run one at a time, in this process: a second
    request waits until the search of the first one is over. So a search never
    overlaps another choice of the same discovery, and a repeated choice sees
    the finished search instead of starting another. The database checks in the
    persistence layer stay in place as a second line of defense. The lock is
    per process, which fits the single local server this app runs as.
    """
    with _lock_for(discovery_id):
        return _select_candidate(conn, providers, discovery_id, candidate_id)


def _select_candidate(
    conn: sqlite3.Connection, providers: Providers, discovery_id: str, candidate_id: str
) -> DiscoveryResult:
    record = store.get(conn, discovery_id)
    if record is None:
        raise DiscoveryNotFound(discovery_id)
    if record.outcome != "ambiguous":
        raise SelectionConflict("discovery is not ambiguous")
    if candidate_id not in {c.id for c in record.candidates}:
        raise SelectionConflict("candidate does not belong to this discovery")

    if record.selected_candidate_id == candidate_id and record.searched:
        return DiscoveryResult(record)

    store.set_selection(conn, discovery_id, candidate_id)
    conn.commit()
    step = _search_and_maybe_confirm(conn, providers, discovery_id, candidate_id)
    return DiscoveryResult(_reload(conn, discovery_id), step.search_error, step.notice)