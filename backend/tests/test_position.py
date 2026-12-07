"""Resume reading: saved paragraph, cache hit, regeneration, and the warning.

No network and no live model: pages come from ``FakePageFetch``, language from
``FakeLanguageId``, and the model from ``FakeLlm``.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from app.persistence import reading as reading_store
from app.persistence import works
from app.prompts import LITERARY, Prompt, load_prompt
from app.providers.fakes import FakeLanguageId, FakeLlm, FakePageFetch
from tests.test_reading import (
    CHAPTER_URL,
    SOURCE_TEXT,
    WORK_URL,
    _chapter_html,
    _model_json,
    _seed_work,
)

OTHER_WORK_URL = "https://novels.test/series/other"

FIVE_PARAGRAPHS = [f"Parágrafo {i}." for i in range(5)]


def _store_reading(db: sqlite3.Connection, chapter_id: str, paragraphs: list[str]) -> None:
    reading_store.upsert_reading(
        db,
        chapter_id=chapter_id,
        paragraphs=paragraphs,
        prompt_version=LITERARY,
        source_hash="h",
    )
    db.commit()


def _put(client: TestClient, work_id: str, chapter_id: str, index: int):
    return client.put(
        f"/api/works/{work_id}/position",
        json={"chapter_id": chapter_id, "paragraph_index": index},
    )


def _translate(
    client: TestClient,
    work_id: str,
    chapter_id: str,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
):
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    return client.get(f"/api/works/{work_id}/chapters/{chapter_id}")


# ------------------------------------------------------------- paragraph restore


def test_a_new_work_has_no_position(client: TestClient, db: sqlite3.Connection) -> None:
    work_id, _ = _seed_work(db)

    assert client.get(f"/api/works/{work_id}").json()["position"] is None
    assert client.get("/api/works").json()[0]["position"] is None


def test_saved_position_comes_back_on_the_work_and_on_the_shelf(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_ids = _seed_work(db, chapters=2)
    _store_reading(db, chapter_ids[1], FIVE_PARAGRAPHS)

    saved = _put(client, work_id, chapter_ids[1], 3)

    assert saved.status_code == 200
    assert saved.json() == {"chapter_id": chapter_ids[1], "paragraph_index": 3}
    expected = {"chapter_id": chapter_ids[1], "paragraph_index": 3}
    assert client.get(f"/api/works/{work_id}").json()["position"] == expected
    shelf = client.get("/api/works").json()
    assert [w["position"] for w in shelf if w["id"] == work_id] == [expected]


def test_opening_the_same_address_again_returns_the_position(
    client: TestClient, db: sqlite3.Connection, fetch: FakePageFetch
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)
    _put(client, work_id, chapter_ids[0], 2)
    fetch.pages[WORK_URL] = (
        "<html><body><ul>"
        "<li><a href='/series/rodya/chapter-1'>Chapter 1</a></li>"
        "</ul></body></html>"
    )

    reopened = client.post("/api/works", json={"source_url": WORK_URL})

    assert reopened.status_code == 200
    body = reopened.json()
    assert body["already_existed"] is True
    assert body["position"] == {"chapter_id": chapter_ids[0], "paragraph_index": 2}


def test_there_is_one_position_per_work_and_a_new_save_replaces_it(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_ids = _seed_work(db, chapters=2)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)
    _store_reading(db, chapter_ids[1], FIVE_PARAGRAPHS)

    _put(client, work_id, chapter_ids[0], 4)
    _put(client, work_id, chapter_ids[1], 1)

    rows = db.execute("SELECT work_id, chapter_id, paragraph_index FROM reading_position").fetchall()
    assert [(r["work_id"], r["chapter_id"], r["paragraph_index"]) for r in rows] == [
        (work_id, chapter_ids[1], 1)
    ]


def test_each_work_keeps_its_own_position(client: TestClient, db: sqlite3.Connection) -> None:
    first_id, first_chapters = _seed_work(db)
    other = works.create(
        db,
        OTHER_WORK_URL,
        [works.NewChapter(title="Other 1", source_url=f"{OTHER_WORK_URL}/1")],
    )
    db.commit()
    _store_reading(db, first_chapters[0], FIVE_PARAGRAPHS)
    _store_reading(db, other.chapters[0].id, FIVE_PARAGRAPHS)

    _put(client, first_id, first_chapters[0], 1)
    _put(client, other.id, other.chapters[0].id, 4)

    by_id = {w["id"]: w["position"] for w in client.get("/api/works").json()}
    assert by_id[first_id] == {"chapter_id": first_chapters[0], "paragraph_index": 1}
    assert by_id[other.id] == {"chapter_id": other.chapters[0].id, "paragraph_index": 4}


def test_paragraph_is_limited_to_the_last_stored_paragraph(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)

    saved = _put(client, work_id, chapter_ids[0], 99)

    assert saved.status_code == 200
    assert saved.json()["paragraph_index"] == 4
    assert client.get(f"/api/works/{work_id}").json()["position"]["paragraph_index"] == 4


def test_a_chapter_with_no_reading_keeps_the_position_at_the_start(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_ids = _seed_work(db)

    saved = _put(client, work_id, chapter_ids[0], 6)

    assert saved.status_code == 200
    assert saved.json()["paragraph_index"] == 0


@pytest.mark.parametrize("index", [-1, "3", None, 1.5])
def test_paragraph_must_be_an_integer_from_zero(
    client: TestClient, db: sqlite3.Connection, index: object
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)
    _put(client, work_id, chapter_ids[0], 2)

    response = client.put(
        f"/api/works/{work_id}/position",
        json={"chapter_id": chapter_ids[0], "paragraph_index": index},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert client.get(f"/api/works/{work_id}").json()["position"]["paragraph_index"] == 2


def test_unknown_work_is_not_found(client: TestClient) -> None:
    response = _put(client, "missing", "c1", 0)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_chapter_of_another_work_is_not_accepted(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, _ = _seed_work(db)
    other = works.create(
        db,
        OTHER_WORK_URL,
        [works.NewChapter(title="Other 1", source_url=f"{OTHER_WORK_URL}/1")],
    )
    db.commit()

    response = _put(client, work_id, other.chapters[0].id, 0)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert db.execute("SELECT COUNT(*) FROM reading_position").fetchone()[0] == 0


def test_saving_the_position_never_calls_the_model_or_the_source_page(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)

    _put(client, work_id, chapter_ids[0], 2)

    assert llm.calls == []
    assert fetch.fetched == []


# ------------------------------------------------------------- cache hit


def test_reopening_the_same_chapter_shows_the_same_text_without_a_second_model_call(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    first = _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    assert first.status_code == 200

    llm.fail_next("the model must not be called again")
    second = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert second.status_code == 200
    assert second.json()["served_from_cache"] is True
    assert second.json()["paragraphs"] == first.json()["paragraphs"]
    assert second.json().get("warning") is None
    assert len(llm.calls) == 1


def test_the_saved_position_survives_reopening_the_chapter(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    _put(client, work_id, chapter_ids[0], 1)

    client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert client.get(f"/api/works/{work_id}").json()["position"] == {
        "chapter_id": chapter_ids[0],
        "paragraph_index": 1,
    }


# ------------------------------------------------------------- regeneration


def test_a_changed_source_regenerates_the_reading(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    fetch.pages[CHAPTER_URL] = _chapter_html(
        "Rodja left the forge.\n\nThe hammer fell silent on the anvil."
    )
    llm.queue(
        _model_json(
            paragraphs=["Ródjia deixou a forja.", "O martelo calou na bigorna."],
        )
    )

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    body = response.json()
    assert body["served_from_cache"] is False
    assert body["paragraphs"] == ["Ródjia deixou a forja.", "O martelo calou na bigorna."]
    assert len(llm.calls) == 2


def test_a_new_prompt_version_regenerates_a_stored_reading(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch: MonkeyPatch,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    active = load_prompt(LITERARY)
    newer = Prompt(version="literary_pt_v3", text=active.text + "\nNova versão.")
    monkeypatch.setattr("app.domain.reading.load_prompt", lambda _version: newer)
    llm.queue(
        _model_json(
            paragraphs=["Ródjia cruzou a porta da forja.", "O martelo respondeu à bigorna."],
        )
    )

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    body = response.json()
    assert body["served_from_cache"] is False
    assert body["prompt_version"] == "literary_pt_v3"
    assert body["paragraphs"][0] == "Ródjia cruzou a porta da forja."
    assert len(llm.calls) == 2
    assert llm.calls[1].system == newer.text
    stored = db.execute("SELECT prompt_version FROM reading").fetchone()
    assert stored["prompt_version"] == "literary_pt_v3"


# ------------------------------------------------------------- warning


def test_failed_regeneration_keeps_the_prior_reading_with_a_warning(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    first = _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    fetch.pages[CHAPTER_URL] = _chapter_html(
        "Rodja left the forge.\n\nThe hammer fell silent on the anvil."
    )
    llm.fail_next("model is down")

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    body = response.json()
    assert body["warning"]
    assert body["paragraphs"] == first.json()["paragraphs"]
    stored = db.execute("SELECT paragraphs FROM reading").fetchall()
    assert len(stored) == 1


def test_failed_regeneration_does_not_move_the_saved_position(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _translate(client, work_id, chapter_ids[0], fetch, llm, language)
    _put(client, work_id, chapter_ids[0], 1)
    fetch.pages[CHAPTER_URL] = _chapter_html("Changed.\n\nAlso changed.")
    llm.fail_next("model is down")

    client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert client.get(f"/api/works/{work_id}").json()["position"] == {
        "chapter_id": chapter_ids[0],
        "paragraph_index": 1,
    }


def test_a_shorter_regenerated_reading_pulls_the_saved_position_back_in_range(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)
    _put(client, work_id, chapter_ids[0], 4)
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())  # two paragraphs replace the five stored ones

    reread = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert reread.status_code == 200
    assert len(reread.json()["paragraphs"]) == 2
    expected = {"chapter_id": chapter_ids[0], "paragraph_index": 1}
    assert client.get(f"/api/works/{work_id}").json()["position"] == expected
    assert client.get("/api/works").json()[0]["position"] == expected


def test_a_regenerated_reading_leaves_a_position_in_range_and_other_chapters_alone(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db, chapters=2)
    _store_reading(db, chapter_ids[0], FIVE_PARAGRAPHS)
    _store_reading(db, chapter_ids[1], FIVE_PARAGRAPHS)
    _put(client, work_id, chapter_ids[1], 4)
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())

    client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert client.get(f"/api/works/{work_id}").json()["position"] == {
        "chapter_id": chapter_ids[1],
        "paragraph_index": 4,
    }
