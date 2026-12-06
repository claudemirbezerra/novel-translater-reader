"""US1: find the original title and the sites. Never creates a work.

Runs against the fakes only: no model, no search, no network.
"""

import json
import sqlite3
import threading

import pytest
from fastapi.testclient import TestClient

from app.domain import discovery
from app.persistence import discovery as store
from app.persistence.db import connect
from app.prompts import TITLE_IDENTIFY, load_prompt
from app.providers.fakes import FakeLlm, FakePageFetch, FakeWebSearch
from app.providers.ports import LlmError, SearchError, SearchResult

RODYA_JA = "ロディア・ザ・ハンマー"
OTHER_JA = "ハンマーの少年"


def reply(outcome: str, *titles: str) -> str:
    return json.dumps(
        {"outcome": outcome, "candidates": [{"original_title": t} for t in titles]},
        ensure_ascii=False,
    )


def sites(n: int, mention: str = RODYA_JA) -> list[SearchResult]:
    """Organic results that talk about `mention`, so the title is confirmed."""
    return [
        SearchResult(
            title=f"Site {i}",
            url=f"https://site{i}.test/novel",
            snippet=f"Trecho {i} sobre {mention}",
        )
        for i in range(1, n + 1)
    ]


def discover(client: TestClient, title: str = "Rodya the hammer", language: str = "ja"):
    return client.post("/api/discoveries", json={"title": title, "target_language": language})


def db_count(db_path, table: str) -> int:
    conn = connect(db_path)
    try:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()


# ----------------------------------------------------------------- single


def test_single_novel_returns_original_title_and_up_to_ten_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(3)

    response = discover(client)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "single"
    assert body["target_language"] == "ja"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA_JA]
    assert body["selected_candidate_id"] == body["candidates"][0]["id"]
    assert [s["rank"] for s in body["sites"]] == [1, 2, 3]
    assert body["sites"][0] == {
        "rank": 1,
        "title": "Site 1",
        "url": "https://site1.test/novel",
        "snippet": f"Trecho 1 sobre {RODYA_JA}",
    }
    assert "search_error" not in body


def test_single_uses_only_the_title_prompt_and_the_typed_title(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(1)

    discover(client, title="Rodya the hammer", language="ko")

    assert len(llm.calls) == 1
    assert llm.calls[0].system == load_prompt(TITLE_IDENTIFY).text
    assert "target_language: ko" in llm.calls[0].user
    assert "title: Rodya the hammer" in llm.calls[0].user


def test_search_query_is_the_original_title_plus_novel(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(1)

    discover(client)

    assert search.queries == [f"{RODYA_JA} novel"]


def test_more_than_ten_results_are_cut_to_ten_in_provider_order(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(12)

    body = discover(client).json()

    assert [s["rank"] for s in body["sites"]] == list(range(1, 11))
    assert [s["title"] for s in body["sites"]] == [f"Site {i}" for i in range(1, 11)]


def test_fewer_than_ten_results_are_not_padded(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(4)

    assert len(discover(client).json()["sites"]) == 4


def test_a_site_without_snippet_omits_it(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = [SearchResult(title=f"{RODYA_JA} sem trecho", url="https://a.test")]

    site = discover(client).json()["sites"][0]

    assert "snippet" not in site


# ------------------------------------------------- outcomes without sites


@pytest.mark.parametrize("typed", ["", "   ", "\n\t"])
def test_empty_title_never_calls_the_model_or_the_search(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, typed: str
) -> None:
    body = discover(client, title=typed).json()

    assert body["outcome"] == "empty_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert llm.calls == []
    assert search.queries == []


@pytest.mark.parametrize("outcome", ["unrecognized", "no_published_title"])
def test_unknown_or_unpublished_novel_invents_no_title_and_no_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, outcome: str
) -> None:
    llm.queue(reply(outcome))
    search.results = sites(5)

    body = discover(client, title="asdf qwer").json()

    assert body["outcome"] == outcome
    assert body["candidates"] == []
    assert body["sites"] == []
    assert search.queries == []


def test_a_title_not_written_in_the_target_language_is_not_returned(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    # The model answered "single" but gave an English title for `ja`.
    llm.queue(reply("single", "Rodya the Hammer"))
    search.results = sites(5)

    body = discover(client).json()

    assert body["outcome"] == "no_published_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert search.queries == []


def test_korean_requires_hangul(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))  # Japanese title for `ko`
    assert discover(client, language="ko").json()["outcome"] == "no_published_title"

    llm.queue(reply("single", "로디아 더 해머"))
    search.results = sites(1, mention="로디아 더 해머")
    body = discover(client, language="ko").json()
    assert body["outcome"] == "single"
    assert body["candidates"][0]["original_title"] == "로디아 더 해머"


# --------------------------------------------------------------- ambiguous


def test_ambiguous_lists_candidates_and_waits_for_a_choice(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    search.results = sites(5)

    body = discover(client).json()

    assert body["outcome"] == "ambiguous"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA_JA, OTHER_JA]
    assert body["sites"] == []
    assert body.get("selected_candidate_id") is None
    assert search.queries == []


def test_selection_searches_only_the_chosen_title(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    chosen = created["candidates"][1]
    search.results = sites(2, mention=OTHER_JA)

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": chosen["id"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["outcome"] == "ambiguous"
    assert body["selected_candidate_id"] == chosen["id"]
    assert [s["rank"] for s in body["sites"]] == [1, 2]
    assert search.queries == [f"{OTHER_JA} novel"]
    assert len(llm.calls) == 1  # selection does not call the model again


def test_changing_the_choice_replaces_the_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    first, second = created["candidates"]
    url = f"/api/discoveries/{created['id']}/selection"

    search.results = sites(3)
    client.post(url, json={"candidate_id": first["id"]})
    search.results = [SearchResult(title=f"Outro {OTHER_JA}", url="https://outro.test")]
    body = client.post(url, json={"candidate_id": second["id"]}).json()

    assert body["selected_candidate_id"] == second["id"]
    assert [s["title"] for s in body["sites"]] == [f"Outro {OTHER_JA}"]
    assert search.queries == [f"{RODYA_JA} novel", f"{OTHER_JA} novel"]


def test_repeating_the_same_choice_does_not_search_again(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    url = f"/api/discoveries/{created['id']}/selection"
    payload = {"candidate_id": created["candidates"][0]["id"]}
    search.results = sites(3)

    first = client.post(url, json=payload).json()
    second = client.post(url, json=payload).json()

    assert second["sites"] == first["sites"]
    assert len(search.queries) == 1


def test_a_confirmed_search_is_marked_complete(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(2)

    body = discover(client).json()

    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row["searched_at"] is not None


def test_a_failed_search_is_not_marked_complete(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.error = SearchError("down")

    body = discover(client).json()

    row = db.execute(
        "SELECT searched_at FROM discovery_selection WHERE discovery_id = ?", (body["id"],)
    ).fetchone()
    assert row["searched_at"] is None


def test_duplicate_candidates_collapse_and_a_lone_one_is_single(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, RODYA_JA))
    search.results = sites(2)

    body = discover(client).json()

    assert body["outcome"] == "single"
    assert len(body["candidates"]) == 1
    assert len(body["sites"]) == 2


# --------------------------------------------------------- selection errors


def test_selecting_on_an_unknown_discovery_is_404(client: TestClient) -> None:
    response = client.post("/api/discoveries/nope/selection", json={"candidate_id": "x"})

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_selecting_a_candidate_of_another_discovery_is_409(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA), reply("ambiguous", "別の作品", "三つ目"))
    first = discover(client).json()
    second = discover(client, title="Other").json()

    response = client.post(
        f"/api/discoveries/{first['id']}/selection",
        json={"candidate_id": second["candidates"][0]["id"]},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"
    assert search.queries == []


def test_selecting_an_unknown_candidate_is_409(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": "missing"}
    )

    assert response.status_code == 409
    assert search.queries == []


@pytest.mark.parametrize("outcome", ["single", "unrecognized"])
def test_selecting_when_the_discovery_is_not_ambiguous_is_409(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, outcome: str
) -> None:
    llm.queue(reply(outcome, RODYA_JA) if outcome == "single" else reply(outcome))
    search.results = sites(2)
    created = discover(client).json()
    candidate_id = (created["candidates"] or [{"id": "x"}])[0]["id"]
    queries_before = list(search.queries)

    response = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": candidate_id}
    )

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"
    assert search.queries == queries_before


# ------------------------------------------------------------ search failure


def test_search_failure_keeps_the_title_and_reports_search_error(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.error = SearchError("provider down")

    response = discover(client)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "single"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA_JA]
    assert body["sites"] == []
    assert body["search_error"]["message"]
    assert "provider down" not in body["search_error"]["message"]


def test_selection_search_failure_then_retry_searches_again(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    url = f"/api/discoveries/{created['id']}/selection"
    payload = {"candidate_id": created["candidates"][0]["id"]}

    search.error = SearchError("down")
    failed = client.post(url, json=payload).json()
    assert failed["sites"] == []
    assert failed["search_error"]["message"]
    assert failed["selected_candidate_id"] == payload["candidate_id"]

    search.error = None
    search.results = sites(2)
    retried = client.post(url, json=payload).json()
    assert len(retried["sites"]) == 2
    assert "search_error" not in retried
    assert len(search.queries) == 2


# --------------------------------------------------------------- model failure


@pytest.mark.parametrize(
    "answer",
    [
        LlmError("model down"),
        "not json at all",
        json.dumps(["list"]),
        json.dumps({"outcome": "maybe", "candidates": []}),
        json.dumps({"outcome": "single", "candidates": []}),
        json.dumps({"outcome": "unrecognized", "candidates": [{"original_title": RODYA_JA}]}),
        json.dumps({"outcome": "single", "candidates": [{"original_title": 123}]}),
        json.dumps({"outcome": "single", "candidates": [RODYA_JA]}),
        json.dumps({"outcome": "single"}),
    ],
)
def test_a_failed_or_unusable_model_answer_is_a_502_and_stores_nothing(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, db_path, answer
) -> None:
    llm.queue(answer)

    response = discover(client)

    assert response.status_code == 502
    assert response.json()["code"] == "unreachable"
    assert search.queries == []
    assert db_count(db_path, "discovery") == 0


def test_a_fenced_json_answer_is_accepted(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(f"```json\n{reply('single', RODYA_JA)}\n```")
    search.results = sites(1)

    assert discover(client).json()["outcome"] == "single"


# ------------------------------------------------------ request and storage


@pytest.mark.parametrize("payload", [{"title": "x", "target_language": "en"}, {"title": "x"}, {}])
def test_bad_requests_are_invalid_request(client: TestClient, payload: dict) -> None:
    response = client.post("/api/discoveries", json=payload)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


def test_discovery_creates_no_work_and_opens_no_site(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, fetch: FakePageFetch, db_path
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(10)

    discover(client)

    assert db_count(db_path, "work") == 0
    assert db_count(db_path, "chapter") == 0
    assert fetch.fetched == []


def test_discovery_is_stored_with_prompt_version_candidate_selection_and_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = sites(3)

    body = discover(client).json()

    row = db.execute("SELECT * FROM discovery WHERE id = ?", (body["id"],)).fetchone()
    assert (row["typed_title"], row["target_language"], row["outcome"]) == (
        "Rodya the hammer",
        "ja",
        "single",
    )
    assert row["prompt_version"] == "title_identify_v1"
    assert db.execute("SELECT COUNT(*) FROM discovery_candidate").fetchone()[0] == 1
    selection = db.execute("SELECT candidate_id FROM discovery_selection").fetchone()
    assert selection["candidate_id"] == body["candidates"][0]["id"]
    assert db.execute("SELECT COUNT(*) FROM discovery_site").fetchone()[0] == 3


def test_empty_title_is_stored_without_prompt_version(
    client: TestClient, db: sqlite3.Connection
) -> None:
    body = discover(client, title="").json()

    row = db.execute("SELECT * FROM discovery WHERE id = ?", (body["id"],)).fetchone()
    assert (row["outcome"], row["prompt_version"]) == ("empty_title", None)
    assert db.execute("SELECT COUNT(*) FROM discovery_candidate").fetchone()[0] == 0


# -------------------------------------------- the title is confirmed by the search

UNCONFIRMED = "ハンマーのロディア"  # plausible, but no result mentions it
THIRD_JA = "三つ目の作品"


def unrelated(n: int = 5) -> list[SearchResult]:
    return [
        SearchResult(title=f"Warhammer {i}", url=f"https://w{i}.test", snippet="Miniaturas")
        for i in range(1, n + 1)
    ]


def test_a_title_no_result_mentions_is_not_shown_and_has_no_sites(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch, db: sqlite3.Connection
) -> None:
    llm.queue(reply("single", UNCONFIRMED))
    search.results = unrelated()

    response = discover(client)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "no_published_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert body.get("selected_candidate_id") is None
    assert body["notice"]
    assert UNCONFIRMED not in response.text
    assert search.queries == [f"{UNCONFIRMED} novel"]
    assert db.execute("SELECT COUNT(*) FROM discovery_candidate").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM discovery_site").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM discovery_selection").fetchone()[0] == 0
    stored = db.execute("SELECT outcome FROM discovery WHERE id = ?", (body["id"],)).fetchone()
    assert stored["outcome"] == "no_published_title"


def test_zero_results_cannot_confirm_a_title(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = []

    body = discover(client).json()

    assert body["outcome"] == "no_published_title"
    assert body["sites"] == []
    assert body["notice"]


def test_a_title_in_a_result_title_alone_is_confirmed(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = [SearchResult(title=f"{RODYA_JA} | Capítulo 1", url="https://a.test")]

    body = discover(client).json()

    assert body["outcome"] == "single"
    assert len(body["sites"]) == 1
    assert "notice" not in body


def test_the_same_title_a_few_results_down_is_confirmed(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", RODYA_JA))
    search.results = unrelated(4) + sites(1)

    body = discover(client).json()

    assert body["outcome"] == "single"
    assert len(body["sites"]) == 5  # all organic results are kept, in order


def test_a_hallucinated_title_next_to_the_real_one_is_not_confirmed(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", UNCONFIRMED))
    search.results = [
        SearchResult(
            title="ロディア・ザ・ハンマー：フラれてから始まるファンタジー",
            url="https://real.test",
            snippet="第1章",
        )
    ]

    assert discover(client).json()["outcome"] == "no_published_title"


def test_a_failed_search_keeps_the_title_even_though_it_could_not_be_confirmed(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("single", UNCONFIRMED))
    search.error = SearchError("down")

    body = discover(client).json()

    assert body["outcome"] == "single"
    assert [c["original_title"] for c in body["candidates"]] == [UNCONFIRMED]
    assert body["search_error"]["message"]
    assert "notice" not in body


def test_an_unconfirmed_choice_is_removed_and_the_rest_wait_for_a_choice(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, UNCONFIRMED, THIRD_JA))
    created = discover(client).json()
    bad = created["candidates"][1]
    search.results = unrelated()

    body = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": bad["id"]}
    ).json()

    assert body["outcome"] == "ambiguous"
    assert [c["original_title"] for c in body["candidates"]] == [RODYA_JA, THIRD_JA]
    assert body["sites"] == []
    assert body.get("selected_candidate_id") is None
    assert body["notice"]
    assert UNCONFIRMED not in str(body)
    assert search.queries == [f"{UNCONFIRMED} novel"]  # nothing else is searched


def test_choosing_a_removed_candidate_again_is_a_conflict(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, UNCONFIRMED, THIRD_JA))
    created = discover(client).json()
    bad = created["candidates"][1]
    search.results = unrelated()
    url = f"/api/discoveries/{created['id']}/selection"
    client.post(url, json={"candidate_id": bad["id"]})

    response = client.post(url, json={"candidate_id": bad["id"]})

    assert response.status_code == 409
    assert len(search.queries) == 1


def test_when_one_candidate_is_left_it_becomes_single_and_is_confirmed(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, UNCONFIRMED))
    created = discover(client).json()
    bad, good = created["candidates"][1], created["candidates"][0]
    search.results_by_query = {
        f"{UNCONFIRMED} novel": unrelated(),
        f"{RODYA_JA} novel": sites(3),
    }

    body = client.post(
        f"/api/discoveries/{created['id']}/selection", json={"candidate_id": bad["id"]}
    ).json()

    assert body["outcome"] == "single"
    assert [c["id"] for c in body["candidates"]] == [good["id"]]
    assert body["selected_candidate_id"] == good["id"]
    assert len(body["sites"]) == 3
    assert body["notice"]
    assert search.queries == [f"{UNCONFIRMED} novel", f"{RODYA_JA} novel"]


def test_when_every_candidate_is_unconfirmed_nothing_is_published(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", UNCONFIRMED, THIRD_JA))
    created = discover(client).json()
    search.results = unrelated()

    body = client.post(
        f"/api/discoveries/{created['id']}/selection",
        json={"candidate_id": created["candidates"][0]["id"]},
    ).json()

    assert body["outcome"] == "no_published_title"
    assert body["candidates"] == []
    assert body["sites"] == []
    assert body["notice"]


# ------------------------------------------------- choosing while a search runs


class InterleavingSearch(FakeWebSearch):
    """Runs `during` once, in the middle of the first search that starts."""

    def __init__(self) -> None:
        super().__init__()
        self.during = None

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        if self.during is not None:
            during, self.during = self.during, None
            during()
        return super().search(query, limit=limit)


def test_a_search_that_finishes_after_another_choice_does_not_overwrite_it(
    db_path, db: sqlite3.Connection, providers
) -> None:
    # Request A chooses RODYA, and while its search runs, request B chooses OTHER.
    interleaving = InterleavingSearch()
    interleaving.results_by_query = {
        f"{RODYA_JA} novel": sites(3, RODYA_JA),
        f"{OTHER_JA} novel": sites(2, OTHER_JA),
    }
    providers.search = interleaving
    created = store.create(
        db,
        typed_title="Rodya",
        target_language="ja",
        outcome="ambiguous",
        prompt_version=None,
        candidate_titles=[RODYA_JA, OTHER_JA],
    )
    db.commit()
    rodya, other = created.candidates
    other_conn = connect(db_path)
    interleaving.during = lambda: discovery.select_candidate(
        other_conn, providers, created.id, other.id
    )
    try:
        discovery.select_candidate(db, providers, created.id, rodya.id)
    finally:
        other_conn.close()

    record = store.get(db, created.id)
    assert record is not None
    assert record.selected_candidate_id == other.id
    assert record.searched is True
    assert len(record.sites) == 2
    assert all(OTHER_JA in (s.snippet or "") for s in record.sites)


def test_an_unconfirmed_search_keeps_the_sites_of_the_choice_made_meanwhile(
    db_path, db: sqlite3.Connection, providers
) -> None:
    # A is unconfirmed and is removed while B is the chosen one: B keeps its sites.
    interleaving = InterleavingSearch()
    interleaving.results_by_query = {
        f"{UNCONFIRMED} novel": unrelated(),
        f"{OTHER_JA} novel": sites(2, OTHER_JA),
        f"{RODYA_JA} novel": sites(3, RODYA_JA),
    }
    providers.search = interleaving
    created = store.create(
        db,
        typed_title="Rodya",
        target_language="ja",
        outcome="ambiguous",
        prompt_version=None,
        candidate_titles=[UNCONFIRMED, OTHER_JA, RODYA_JA],
    )
    db.commit()
    bad, other, _ = created.candidates
    other_conn = connect(db_path)
    interleaving.during = lambda: discovery.select_candidate(
        other_conn, providers, created.id, other.id
    )
    try:
        discovery.select_candidate(db, providers, created.id, bad.id)
    finally:
        other_conn.close()

    record = store.get(db, created.id)
    assert record is not None
    assert record.selected_candidate_id == other.id
    assert record.searched is True
    assert len(record.sites) == 2
    # The verdict was for a title no longer chosen, so nothing was removed.
    assert len(record.candidates) == 3


@pytest.mark.parametrize("second", ["same", "other"])
def test_a_second_choice_waits_for_the_search_in_progress(
    db_path, db: sqlite3.Connection, providers, second: str
) -> None:
    # While the search of RODYA runs, another request chooses RODYA again or OTHER.
    # That request must wait for the search to finish, not overlap it.
    waited: list[bool] = []
    interleaving = InterleavingSearch()
    interleaving.results_by_query = {
        f"{RODYA_JA} novel": sites(3, RODYA_JA),
        f"{OTHER_JA} novel": sites(2, OTHER_JA),
    }
    providers.search = interleaving
    created = store.create(
        db,
        typed_title="Rodya",
        target_language="ja",
        outcome="ambiguous",
        prompt_version=None,
        candidate_titles=[RODYA_JA, OTHER_JA],
    )
    db.commit()
    rodya, other = created.candidates
    chosen_later = rodya if second == "same" else other

    def second_request() -> None:
        other_conn = connect(db_path)
        try:
            discovery.select_candidate(other_conn, providers, created.id, chosen_later.id)
        finally:
            other_conn.close()

    worker = threading.Thread(target=second_request)

    def during() -> None:
        worker.start()
        worker.join(timeout=0.3)
        waited.append(worker.is_alive())  # still blocked by the search in progress

    interleaving.during = during
    discovery.select_candidate(db, providers, created.id, rodya.id)
    worker.join(timeout=5)

    assert waited == [True]
    record = store.get(db, created.id)
    assert record is not None
    assert record.selected_candidate_id == chosen_later.id
    assert record.searched is True
    expected_sites = 3 if second == "same" else 2
    assert len(record.sites) == expected_sites
    expected_queries = [f"{RODYA_JA} novel"]
    if second == "other":
        expected_queries.append(f"{OTHER_JA} novel")
    assert interleaving.queries == expected_queries


def test_a_stale_unconfirmed_verdict_does_not_reset_a_finished_choice(
    db_path, db: sqlite3.Connection, providers
) -> None:
    # Two candidates. A is chosen and its search is slow; B is chosen and finishes.
    # A's search then comes back unconfirmed: B's finished search must survive.
    interleaving = InterleavingSearch()
    interleaving.results_by_query = {
        f"{UNCONFIRMED} novel": unrelated(),
        f"{OTHER_JA} novel": sites(2, OTHER_JA),
    }
    providers.search = interleaving
    created = store.create(
        db,
        typed_title="Rodya",
        target_language="ja",
        outcome="ambiguous",
        prompt_version=None,
        candidate_titles=[UNCONFIRMED, OTHER_JA],
    )
    db.commit()
    bad, other = created.candidates
    other_conn = connect(db_path)
    interleaving.during = lambda: discovery.select_candidate(
        other_conn, providers, created.id, other.id
    )
    try:
        discovery.select_candidate(db, providers, created.id, bad.id)
    finally:
        other_conn.close()

    record = store.get(db, created.id)
    assert record is not None
    assert record.selected_candidate_id == other.id
    assert record.searched is True
    assert len(record.sites) == 2
    assert record.outcome == "ambiguous"
    # B was searched once (during A's search), and not again after A's verdict.
    assert interleaving.queries == [f"{OTHER_JA} novel", f"{UNCONFIRMED} novel"]
