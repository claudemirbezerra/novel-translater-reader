"""US1: recover the published original name. Never creates a work. No sites yet.

Runs against the fakes only: no live model, no live search, no network.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.persistence.db import connect
from app.providers.fakes import FakeLlm, FakePageFetch, FakeWebSearch
from app.providers.ports import SearchError, SearchResult

RODYA = "鉄槌のロージャ ～フラレた後のファンタジー～"
RODYA_SHORT = "鉄槌のロージャ"
OTHER = "ハンマーの少年"


def original_name_hits(mention: str = RODYA, n: int = 1) -> list[SearchResult]:
    return [
        SearchResult(
            title=f"Result {i}",
            url=f"https://result{i}.test",
            snippet=f"Original name: {mention}",
        )
        for i in range(1, n + 1)
    ]


def discover(client: TestClient, title: str = "Rodya the hammer"):
    return client.post("/api/discoveries", json={"title": title})


def db_count(db_path, table: str) -> int:
    conn = connect(db_path)
    try:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()


# ----------------------------------------------------------------- single


def test_create_searches_original_name_and_returns_zero_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    search.results = original_name_hits()

    response = discover(client)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "single"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA]
    assert body["selected_candidate_id"] == body["candidates"][0]["id"]
    assert body["sites"] == []
    assert "search_error" not in body
    assert "target_language" not in body or body.get("target_language") in (None, "")
    assert search.queries == ["Rodya the hammer original name"]
    assert llm.calls == []


def test_verbatim_snippet_span_becomes_the_single_candidate(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = [
        SearchResult(
            title="Rodya the Hammer wiki",
            url="https://w.test",
            snippet=f"Published as {RODYA} in Japan.",
        )
    ]

    body = discover(client).json()

    assert body["outcome"] == "single"
    assert body["candidates"][0]["original_title"] == RODYA
    assert body["sites"] == []


def test_typed_title_echo_is_not_a_candidate(client: TestClient, search: FakeWebSearch) -> None:
    search.results = [
        SearchResult(
            title="Rodya the hammer original name",
            url="https://a.test",
            snippet="Looking up Rodya the hammer online.",
        )
    ]

    body = discover(client).json()

    assert body["outcome"] == "no_published_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert "search_error" not in body


def test_normalized_title_collapses_internal_spaces(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = original_name_hits()

    discover(client, title="  Rodya   the   hammer  ")

    assert search.queries == ["Rodya the hammer original name"]


# ------------------------------------------------- outcomes without sites


@pytest.mark.parametrize("typed", ["", "   ", "\n\t"])
def test_empty_title_is_empty_title_with_no_search(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, typed: str
) -> None:
    body = discover(client, title=typed).json()

    assert body["outcome"] == "empty_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert search.queries == []
    assert llm.calls == []


def test_provider_failure_is_unrecognized_with_search_error(
    client: TestClient, search: FakeWebSearch, db_path
) -> None:
    search.error = SearchError("provider down")

    response = discover(client)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "unrecognized"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert body["search_error"]["message"]
    assert "provider down" not in body["search_error"]["message"]
    assert db_count(db_path, "discovery_candidate") == 0


def test_results_with_no_original_are_no_published_title(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = [
        SearchResult(title="Warhammer lore", url="https://w.test", snippet="Miniatures only")
    ]

    body = discover(client, title="asdf qwer").json()

    assert body["outcome"] == "no_published_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert "search_error" not in body
    assert search.queries == ["asdf qwer original name"]


# --------------------------------------------------------------- ambiguous


def test_two_non_prefix_candidates_are_ambiguous_without_sites(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=OTHER, url="https://b.test"),
    ]

    body = discover(client, title="hammer").json()

    assert body["outcome"] == "ambiguous"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA_SHORT, OTHER]
    assert body["sites"] == []
    assert body.get("selected_candidate_id") is None
    assert search.queries == ["hammer original name"]


def test_selection_stores_choice_without_searching_again(
    client: TestClient, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    search.results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=OTHER, url="https://b.test"),
    ]
    created = discover(client, title="hammer").json()
    chosen = created["candidates"][1]
    queries_before = list(search.queries)

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": chosen["id"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["selected_candidate_id"] == chosen["id"]
    assert body["sites"] == []
    assert search.queries == queries_before
    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row["searched_at"] is None


def test_single_selection_has_null_searched_at(
    client: TestClient, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    search.results = original_name_hits()

    body = discover(client).json()

    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row is not None
    assert row["searched_at"] is None


# --------------------------------------------------------- selection errors


def test_selecting_on_an_unknown_discovery_is_404(client: TestClient) -> None:
    response = client.post("/api/discoveries/nope/selection", json={"candidate_id": "x"})

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_selecting_a_candidate_of_another_discovery_is_409(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=OTHER, url="https://b.test"),
    ]
    first = discover(client, title="hammer").json()
    search.results = [
        SearchResult(title="別の作品", url="https://c.test"),
        SearchResult(title="三つ目", url="https://d.test"),
    ]
    second = discover(client, title="Other").json()

    response = client.post(
        f"/api/discoveries/{first['id']}/selection",
        json={"candidate_id": second["candidates"][0]["id"]},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


def test_selecting_an_unknown_candidate_is_409(
    client: TestClient, search: FakeWebSearch
) -> None:
    search.results = [
        SearchResult(title=RODYA_SHORT, url="https://a.test"),
        SearchResult(title=OTHER, url="https://b.test"),
    ]
    created = discover(client, title="hammer").json()

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": "missing"}
    )

    assert response.status_code == 409


@pytest.mark.parametrize("outcome_setup", ["single", "unrecognized"])
def test_selecting_when_the_discovery_is_not_ambiguous_is_409(
    client: TestClient, search: FakeWebSearch, outcome_setup: str
) -> None:
    if outcome_setup == "single":
        search.results = original_name_hits()
        created = discover(client).json()
        candidate_id = created["candidates"][0]["id"]
    else:
        search.error = SearchError("down")
        created = discover(client).json()
        candidate_id = "x"

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": candidate_id}
    )

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


# ------------------------------------------------------ request and storage


def test_missing_title_is_invalid_request(client: TestClient) -> None:
    response = client.post("/api/discoveries", json={})

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


def test_title_only_body_is_accepted(client: TestClient, search: FakeWebSearch) -> None:
    search.results = original_name_hits()

    assert discover(client).status_code == 200


def test_discovery_creates_no_work_and_opens_no_site(
    client: TestClient, search: FakeWebSearch, fetch: FakePageFetch, db_path
) -> None:
    search.results = original_name_hits(n=3)

    discover(client)

    assert db_count(db_path, "work") == 0
    assert db_count(db_path, "chapter") == 0
    assert fetch.fetched == []


def test_discovery_is_stored_without_prompt_or_language(
    client: TestClient, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    search.results = original_name_hits()

    body = discover(client).json()

    row = db.execute("SELECT * FROM discovery WHERE id = ?", (body["id"],)).fetchone()
    assert row["typed_title"] == "Rodya the hammer"
    assert row["target_language"] is None
    assert row["prompt_version"] is None
    assert row["outcome"] == "single"
    assert db.execute("SELECT COUNT(*) FROM discovery_candidate").fetchone()[0] == 1
    selection = db.execute("SELECT candidate_id FROM discovery_selection").fetchone()
    assert selection["candidate_id"] == body["candidates"][0]["id"]
    assert db.execute("SELECT COUNT(*) FROM discovery_site").fetchone()[0] == 0


def test_empty_title_is_stored_without_prompt_version(
    client: TestClient, db: sqlite3.Connection
) -> None:
    body = discover(client, title="").json()

    row = db.execute("SELECT * FROM discovery WHERE id = ?", (body["id"],)).fetchone()
    assert (row["outcome"], row["prompt_version"], row["target_language"]) == (
        "empty_title",
        None,
        None,
    )
    assert db.execute("SELECT COUNT(*) FROM discovery_candidate").fetchone()[0] == 0
