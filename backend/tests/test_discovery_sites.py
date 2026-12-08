"""US2: search sites for a confirmed original title. No work is created here."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.providers.fakes import FakeWebSearch
from app.providers.ports import SearchError, SearchResult

RODYA = "鉄槌のロージャ ～フラレた後のファンタジー～"
OTHER = "ハンマーの少年"


def original_name_hits(mention: str = RODYA) -> list[SearchResult]:
    return [
        SearchResult(
            title="Result",
            url="https://result.test",
            snippet=f"Original name: {mention}",
        )
    ]


def novel_sites(n: int, *, start: int = 1) -> list[SearchResult]:
    return [
        SearchResult(
            title=f"Site {i}",
            url=f"https://site{i}.test/novel",
            snippet=f"Trecho {i}",
        )
        for i in range(start, start + n)
    ]


def create_single(client: TestClient, search: FakeWebSearch, title: str = "Rodya the hammer"):
    search.results_by_query = {f"{title} original name": original_name_hits()}
    search.results = []
    return client.post("/api/discoveries", json={"title": title}).json()


def create_ambiguous(client: TestClient, search: FakeWebSearch):
    search.results_by_query = {
        "hammer original name": [
            SearchResult(title=RODYA.split(" ～")[0], url="https://a.test"),
            SearchResult(title=OTHER, url="https://b.test"),
        ]
    }
    search.results = []
    return client.post("/api/discoveries", json={"title": "hammer"}).json()


def test_create_and_selection_do_not_search_novel_sites(
    client: TestClient, search: FakeWebSearch
) -> None:
    created = create_ambiguous(client, search)
    queries_after_create = list(search.queries)

    client.post(
        f"/api/discoveries/{created['id']}/selection",
        json={"candidate_id": created["candidates"][0]["id"]},
    )

    assert all(q.endswith(" original name") for q in search.queries)
    assert search.queries == queries_after_create + []  # selection adds no query
    assert not any(q.endswith(" novel") for q in search.queries)


def test_sites_searches_confirmed_original_title_plus_novel(
    client: TestClient, search: FakeWebSearch
) -> None:
    created = create_single(client, search)
    search.results_by_query[f"{RODYA} novel"] = novel_sites(3)
    search.queries.clear()

    response = client.post(f"/api/discoveries/{created['id']}/sites")

    assert response.status_code == 200
    body = response.json()
    assert search.queries == [f"{RODYA} novel"]
    assert [s["rank"] for s in body["sites"]] == [1, 2, 3]
    assert body["sites"][0] == {
        "rank": 1,
        "title": "Site 1",
        "url": "https://site1.test/novel",
        "snippet": "Trecho 1",
    }
    assert [c["original_title"] for c in body["candidates"]] == [RODYA]


def test_first_ten_organic_hits_stay_in_order(client: TestClient, search: FakeWebSearch) -> None:
    created = create_single(client, search)
    search.results_by_query[f"{RODYA} novel"] = novel_sites(12)

    body = client.post(f"/api/discoveries/{created['id']}/sites").json()

    assert [s["title"] for s in body["sites"]] == [f"Site {i}" for i in range(1, 11)]
    assert [s["rank"] for s in body["sites"]] == list(range(1, 11))


def test_duplicate_url_is_kept_once_and_list_is_not_backfilled(
    client: TestClient, search: FakeWebSearch
) -> None:
    created = create_single(client, search)
    # Ten organic hits with a later duplicate: nine unique, not padded with an 11th.
    hits = novel_sites(10)
    hits[2] = SearchResult(title="Dup", url=hits[0].url, snippet="repeat")
    search.results_by_query[f"{RODYA} novel"] = hits + novel_sites(1, start=11)

    body = client.post(f"/api/discoveries/{created['id']}/sites").json()

    urls = [s["url"] for s in body["sites"]]
    assert urls.count("https://site1.test/novel") == 1
    assert len(body["sites"]) == 9
    assert "https://site11.test/novel" not in urls


def test_fewer_than_ten_results_stay_short(client: TestClient, search: FakeWebSearch) -> None:
    created = create_single(client, search)
    search.results_by_query[f"{RODYA} novel"] = novel_sites(4)

    assert len(client.post(f"/api/discoveries/{created['id']}/sites").json()["sites"]) == 4


def test_provider_failure_keeps_candidate_and_null_searched_at(
    client: TestClient, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    created = create_single(client, search)
    search.error = SearchError("down")

    response = client.post(f"/api/discoveries/{created['id']}/sites")

    assert response.status_code == 200
    body = response.json()
    assert body["candidates"][0]["original_title"] == RODYA
    assert body["sites"] == []
    assert body["search_error"]["message"]
    assert "down" not in body["search_error"]["message"]
    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row["searched_at"] is None


def test_sites_without_confirmed_candidate_is_409(
    client: TestClient, search: FakeWebSearch
) -> None:
    created = create_ambiguous(client, search)

    response = client.post(f"/api/discoveries/{created['id']}/sites")

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"
    assert not any(q.endswith(" novel") for q in search.queries)


def test_sites_on_unknown_discovery_is_404(client: TestClient) -> None:
    response = client.post("/api/discoveries/missing/sites")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_retry_after_failure_searches_again(
    client: TestClient, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    created = create_single(client, search)
    search.error = SearchError("down")
    client.post(f"/api/discoveries/{created['id']}/sites")

    search.error = None
    search.results_by_query[f"{RODYA} novel"] = novel_sites(2)
    body = client.post(f"/api/discoveries/{created['id']}/sites").json()

    assert len(body["sites"]) == 2
    assert "search_error" not in body
    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row["searched_at"] is not None
