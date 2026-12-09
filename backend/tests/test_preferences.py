"""Reader preferences: theme + chapter_sort, one row, no effect on position."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.persistence import works

DEFAULT = {"theme": "light", "chapter_sort": "source"}


def _seed_position(db: sqlite3.Connection) -> tuple[str, str]:
    record = works.create(
        db,
        "https://novels.test/series/rodya",
        [
            works.NewChapter(title="Chapter 1", source_url="https://novels.test/c/1"),
            works.NewChapter(title="Chapter 2", source_url="https://novels.test/c/2"),
        ],
    )
    chapter_id = record.chapters[1].id
    db.execute(
        "INSERT INTO reading_position (work_id, chapter_id, paragraph_index) VALUES (?, ?, 7)",
        (record.id, chapter_id),
    )
    db.commit()
    return record.id, chapter_id


def _position_rows(db: sqlite3.Connection) -> list[tuple[str, str, int]]:
    rows = db.execute(
        "SELECT work_id, chapter_id, paragraph_index FROM reading_position ORDER BY work_id"
    ).fetchall()
    return [(r["work_id"], r["chapter_id"], r["paragraph_index"]) for r in rows]


def test_preferences_default_to_light_and_source_order(client: TestClient) -> None:
    response = client.get("/api/preferences")

    assert response.status_code == 200
    assert response.json() == DEFAULT


def test_night_is_saved_and_survives_a_new_read(client: TestClient) -> None:
    body = {"theme": "night", "chapter_sort": "source"}
    saved = client.put("/api/preferences", json=body)

    assert saved.status_code == 200
    assert saved.json() == body
    assert client.get("/api/preferences").json() == body


def test_switching_back_to_light_is_saved(client: TestClient) -> None:
    client.put("/api/preferences", json={"theme": "night", "chapter_sort": "source"})
    client.put("/api/preferences", json={"theme": "light", "chapter_sort": "source"})

    assert client.get("/api/preferences").json() == DEFAULT


@pytest.mark.parametrize(
    "body",
    [
        {"theme": "sepia", "chapter_sort": "source"},
        {"theme": "", "chapter_sort": "source"},
        {"theme": None, "chapter_sort": "source"},
        {"theme": "light"},
        {"chapter_sort": "source"},
        {},
    ],
)
def test_invalid_preference_bodies_are_rejected(
    client: TestClient, db: sqlite3.Connection, body: dict[str, object]
) -> None:
    response = client.put("/api/preferences", json=body)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert client.get("/api/preferences").json() == DEFAULT


def test_a_rejected_theme_keeps_the_saved_one(client: TestClient) -> None:
    night = {"theme": "night", "chapter_sort": "source"}
    client.put("/api/preferences", json=night)

    client.put("/api/preferences", json={"theme": "sepia", "chapter_sort": "source"})

    assert client.get("/api/preferences").json() == night


def test_there_is_always_exactly_one_preference_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    for theme in ("night", "light", "night", "night"):
        client.put(
            "/api/preferences",
            json={"theme": theme, "chapter_sort": "source"},
        )

    rows = db.execute(
        "SELECT id, theme, chapter_sort FROM reader_preference"
    ).fetchall()
    assert [(r["id"], r["theme"], r["chapter_sort"]) for r in rows] == [
        (1, "night", "source")
    ]


def test_the_row_is_recreated_if_it_is_missing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("DELETE FROM reader_preference")
    db.commit()

    assert client.get("/api/preferences").json() == DEFAULT
    night = {"theme": "night", "chapter_sort": "source"}
    assert client.put("/api/preferences", json=night).json() == night
    assert db.execute("SELECT COUNT(*) AS n FROM reader_preference").fetchone()["n"] == 1


def test_saving_preferences_does_not_change_the_reading_position(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_id = _seed_position(db)
    before = _position_rows(db)
    assert before == [(work_id, chapter_id, 7)]

    client.put("/api/preferences", json={"theme": "night", "chapter_sort": "reversed"})
    client.put("/api/preferences", json={"theme": "light", "chapter_sort": "source"})

    assert _position_rows(db) == before


def test_reading_preferences_does_not_touch_the_reading_position(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_position(db)
    before = _position_rows(db)

    client.get("/api/preferences")

    assert _position_rows(db) == before


def test_chapter_sort_reversed_round_trips(client: TestClient) -> None:
    body = {"theme": "light", "chapter_sort": "reversed"}
    saved = client.put("/api/preferences", json=body)

    assert saved.status_code == 200
    assert saved.json() == body
    assert client.get("/api/preferences").json() == body


@pytest.mark.parametrize("value", ["random", "", None, "SOURCE"])
def test_invalid_chapter_sort_is_rejected(
    client: TestClient, value: object
) -> None:
    response = client.put(
        "/api/preferences",
        json={"theme": "light", "chapter_sort": value},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert client.get("/api/preferences").json() == DEFAULT
