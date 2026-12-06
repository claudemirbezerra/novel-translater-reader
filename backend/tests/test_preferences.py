"""Theme preference: only light or night, default light, one row, no effect on position."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.persistence import works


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


def test_theme_defaults_to_light(client: TestClient) -> None:
    response = client.get("/api/preferences")

    assert response.status_code == 200
    assert response.json() == {"theme": "light"}


def test_night_is_saved_and_survives_a_new_read(client: TestClient) -> None:
    saved = client.put("/api/preferences", json={"theme": "night"})

    assert saved.status_code == 200
    assert saved.json() == {"theme": "night"}
    assert client.get("/api/preferences").json() == {"theme": "night"}


def test_switching_back_to_light_is_saved(client: TestClient) -> None:
    client.put("/api/preferences", json={"theme": "night"})
    client.put("/api/preferences", json={"theme": "light"})

    assert client.get("/api/preferences").json() == {"theme": "light"}


@pytest.mark.parametrize("body", [{"theme": "sepia"}, {"theme": ""}, {"theme": None}, {}])
def test_only_light_or_night_is_accepted(
    client: TestClient, db: sqlite3.Connection, body: dict[str, object]
) -> None:
    response = client.put("/api/preferences", json=body)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert client.get("/api/preferences").json() == {"theme": "light"}


def test_a_rejected_theme_keeps_the_saved_one(client: TestClient) -> None:
    client.put("/api/preferences", json={"theme": "night"})

    client.put("/api/preferences", json={"theme": "sepia"})

    assert client.get("/api/preferences").json() == {"theme": "night"}


def test_there_is_always_exactly_one_preference_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    for theme in ("night", "light", "night", "night"):
        client.put("/api/preferences", json={"theme": theme})

    rows = db.execute("SELECT id, theme FROM reader_preference").fetchall()
    assert [(r["id"], r["theme"]) for r in rows] == [(1, "night")]


def test_the_row_is_recreated_if_it_is_missing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute("DELETE FROM reader_preference")
    db.commit()

    assert client.get("/api/preferences").json() == {"theme": "light"}
    assert client.put("/api/preferences", json={"theme": "night"}).json() == {"theme": "night"}
    assert db.execute("SELECT COUNT(*) AS n FROM reader_preference").fetchone()["n"] == 1


def test_saving_the_theme_does_not_change_the_reading_position(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_id, chapter_id = _seed_position(db)
    before = _position_rows(db)
    assert before == [(work_id, chapter_id, 7)]

    client.put("/api/preferences", json={"theme": "night"})
    client.put("/api/preferences", json={"theme": "light"})

    assert _position_rows(db) == before


def test_reading_the_theme_does_not_touch_the_reading_position(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_position(db)
    before = _position_rows(db)

    client.get("/api/preferences")

    assert _position_rows(db) == before
