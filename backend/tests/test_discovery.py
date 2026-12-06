"""US1: find the original title and the sites. Never creates a work.

Runs against the fakes only: no model, no search, no network.
"""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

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


def sites(n: int) -> list[SearchResult]:
    return [
        SearchResult(title=f"Site {i}", url=f"https://site{i}.test/novel", snippet=f"Trecho {i}")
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
        "snippet": "Trecho 1",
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
    search.results = [SearchResult(title="Sem trecho", url="https://a.test")]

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
    search.results = sites(1)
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
    search.results = sites(2)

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
    search.results = [SearchResult(title="Outro", url="https://outro.test")]
    body = client.post(url, json={"candidate_id": second["id"]}).json()

    assert body["selected_candidate_id"] == second["id"]
    assert [s["title"] for s in body["sites"]] == ["Outro"]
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


def test_a_search_with_zero_results_is_complete_and_not_retried(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    url = f"/api/discoveries/{created['id']}/selection"
    payload = {"candidate_id": created["candidates"][0]["id"]}
    search.results = []  # the provider answered, with nothing

    first = client.post(url, json=payload).json()
    second = client.post(url, json=payload).json()

    assert first["sites"] == second["sites"] == []
    assert "search_error" not in first and "search_error" not in second
    assert len(search.queries) == 1


def test_choosing_again_after_a_zero_result_search_searches_the_new_choice(
    client: TestClient, llm: FakeLlm, search: FakeWebSearch
) -> None:
    llm.queue(reply("ambiguous", RODYA_JA, OTHER_JA))
    created = discover(client).json()
    first, second = created["candidates"]
    url = f"/api/discoveries/{created['id']}/selection"

    search.results = []
    client.post(url, json={"candidate_id": first["id"]})
    search.results = sites(2)
    body = client.post(url, json={"candidate_id": second["id"]}).json()

    assert len(body["sites"]) == 2
    assert search.queries == [f"{RODYA_JA} novel", f"{OTHER_JA} novel"]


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
