"""Checks the foundation: schema rules, prompts, fakes, JSON errors, and CORS."""

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import ApiError
from app.persistence.db import connect, init_db
from app.prompts import LITERARY, TITLE_IDENTIFY, TITLE_TRANSLATE, load_prompt
from app.providers.fakes import FakeLlm, FakePageFetch, FakeWebSearch
from app.providers.ports import FetchError, LlmError, SearchError, SearchResult
from tests.conftest import TEST_ORIGIN

# ---------------------------------------------------------------- schema


def _work(db: sqlite3.Connection, work_id: str = "w1", url: str = "https://x.test/a") -> None:
    db.execute(
        "INSERT INTO work (id, source_url, created_at) VALUES (?, ?, 'now')",
        (work_id, url),
    )


def _chapter(db: sqlite3.Connection, chapter_id: str, order_index: int, work_id: str = "w1") -> None:
    db.execute(
        "INSERT INTO chapter (id, work_id, source_url, title, order_index)"
        " VALUES (?, ?, 'https://x.test/c', 't', ?)",
        (chapter_id, work_id, order_index),
    )


def test_init_db_is_idempotent_and_seeds_a_single_light_preference(db_path: Path) -> None:
    init_db(db_path)
    conn = connect(db_path)
    rows = conn.execute(
        "SELECT id, theme, chapter_sort FROM reader_preference"
    ).fetchall()
    assert [(r["id"], r["theme"], r["chapter_sort"]) for r in rows] == [
        (1, "light", "source")
    ]


def test_preference_allows_only_one_row_and_known_themes(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO reader_preference (id, theme, chapter_sort) VALUES (2, 'light', 'source')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE reader_preference SET theme = 'sepia'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE reader_preference SET chapter_sort = 'random'")


def test_work_source_url_is_unique(db: sqlite3.Connection) -> None:
    _work(db)
    with pytest.raises(sqlite3.IntegrityError):
        _work(db, work_id="w2")


def test_chapter_order_index_starts_at_zero_and_is_unique_per_work(db: sqlite3.Connection) -> None:
    _work(db)
    _chapter(db, "c0", 0)
    with pytest.raises(sqlite3.IntegrityError):
        _chapter(db, "c0b", 0)
    with pytest.raises(sqlite3.IntegrityError):
        _chapter(db, "cneg", -1)


@pytest.mark.parametrize(
    "bad",
    ["not json", '{"a": "b"}', "42", '"text"', "null", "[1, 2]", '["ok", null]', '["ok", ["nested"]]'],
)
def test_reading_paragraphs_must_be_an_array_of_strings(db: sqlite3.Connection, bad: str) -> None:
    _work(db)
    _chapter(db, "c0", 0)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO reading VALUES ('c0', ?, NULL, 'h', 'now')", (bad,))


def test_reading_paragraphs_accepts_strings_and_an_empty_list_and_guards_updates(
    db: sqlite3.Connection,
) -> None:
    _work(db)
    _chapter(db, "c0", 0)
    db.execute("INSERT INTO reading VALUES ('c0', ?, NULL, 'h', 'now')", (json.dumps(["a", "b"]),))
    db.execute("UPDATE reading SET paragraphs = ?", (json.dumps([]),))
    for bad in ('{"a": "b"}', "[1]", "not json"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE reading SET paragraphs = ?", (bad,))
    assert json.loads(db.execute("SELECT paragraphs FROM reading").fetchone()[0]) == []


def test_glossary_keeps_one_portuguese_form_per_source_form(db: sqlite3.Connection) -> None:
    _work(db)
    db.execute("INSERT INTO glossary_entry VALUES ('w1', 'ロディア', 'Rodya', 0)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO glossary_entry VALUES ('w1', 'ロディア', 'Rodia', 0)")


def test_reading_position_is_one_per_work_and_not_negative(db: sqlite3.Connection) -> None:
    _work(db)
    _chapter(db, "c0", 0)
    db.execute("INSERT INTO reading_position VALUES ('w1', 'c0', 3)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO reading_position VALUES ('w1', 'c0', 4)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE reading_position SET paragraph_index = -1")


def test_reading_position_chapter_must_belong_to_the_same_work(db: sqlite3.Connection) -> None:
    _work(db, "w1", "https://x.test/a")
    _work(db, "w2", "https://x.test/b")
    _chapter(db, "c1", 0, work_id="w1")
    _chapter(db, "c2", 0, work_id="w2")
    db.execute("INSERT INTO reading_position VALUES ('w1', 'c1', 0)")
    # A chapter of another work is refused, on insert and on update.
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO reading_position VALUES ('w2', 'c1', 0)")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE reading_position SET chapter_id = 'c2' WHERE work_id = 'w1'")
    db.execute("INSERT INTO reading_position VALUES ('w2', 'c2', 5)")


def test_deleting_a_chapter_removes_its_position(db: sqlite3.Connection) -> None:
    _work(db)
    _chapter(db, "c0", 0)
    db.execute("INSERT INTO reading_position VALUES ('w1', 'c0', 0)")
    db.execute("DELETE FROM chapter WHERE id = 'c0'")
    assert db.execute("SELECT COUNT(*) FROM reading_position").fetchone()[0] == 0


def test_foreign_keys_are_enforced(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _chapter(db, "orphan", 0, work_id="missing")


def test_discovery_outcome_is_a_closed_set_and_language_may_be_null(
    db: sqlite3.Connection,
) -> None:
    db.execute("INSERT INTO discovery VALUES ('d1', 'title', NULL, 'single', NULL)")
    db.execute("INSERT INTO discovery VALUES ('d2', 'title', 'ja', 'single', 'title_identify_v1')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO discovery VALUES ('d3', 'title', NULL, 'maybe', NULL)")
    db.execute("INSERT INTO discovery VALUES ('d4', '', NULL, 'empty_title', NULL)")


def test_work_chapters_incomplete_is_nullable(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO work (id, source_url, created_at) VALUES ('w1', 'https://x.test/a', 'now')"
    )
    assert db.execute("SELECT chapters_incomplete FROM work WHERE id = 'w1'").fetchone()[0] is None
    db.execute("UPDATE work SET chapters_incomplete = 0 WHERE id = 'w1'")
    db.execute("UPDATE work SET chapters_incomplete = 1 WHERE id = 'w1'")
    assert db.execute("SELECT chapters_incomplete FROM work WHERE id = 'w1'").fetchone()[0] == 1


def test_selection_must_point_at_a_candidate_of_the_same_discovery(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO discovery VALUES ('d1', 't', 'ja', 'ambiguous', NULL)")
    db.execute("INSERT INTO discovery VALUES ('d2', 't', 'ja', 'ambiguous', NULL)")
    db.execute("INSERT INTO discovery_candidate VALUES ('k1', 'd1', 'A')")
    db.execute("INSERT INTO discovery_candidate VALUES ('k2', 'd2', 'B')")
    db.execute("INSERT INTO discovery_selection (discovery_id, candidate_id) VALUES ('d1', 'k1')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO discovery_selection (discovery_id, candidate_id) VALUES ('d2', 'k1')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO discovery_selection (discovery_id, candidate_id) VALUES ('d1', 'k2')")


def test_discovery_sites_rank_is_one_to_ten(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO discovery VALUES ('d1', 't', 'ja', 'single', NULL)")
    for rank in (1, 10):
        db.execute("INSERT INTO discovery_site VALUES ('d1', ?, 't', 'https://x.test', NULL)", (rank,))
    for rank in (0, 11):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO discovery_site VALUES ('d1', ?, 't', 'https://x.test', NULL)", (rank,))


def test_init_db_adds_searched_at_to_a_database_created_before_it_existed(db_path: Path) -> None:
    conn = connect(db_path)
    conn.execute("ALTER TABLE discovery_selection DROP COLUMN searched_at")
    conn.commit()
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(discovery_selection)")]
    assert "searched_at" not in columns

    init_db(db_path)
    init_db(db_path)  # and it stays idempotent

    columns = [r["name"] for r in conn.execute("PRAGMA table_info(discovery_selection)")]
    assert columns.count("searched_at") == 1


def test_init_db_adds_title_columns_to_a_database_created_before_them(db_path: Path) -> None:
    conn = connect(db_path)
    conn.execute("ALTER TABLE work DROP COLUMN source_title")
    conn.execute("ALTER TABLE work DROP COLUMN title_pt")
    conn.execute("ALTER TABLE work DROP COLUMN chapters_incomplete")
    conn.execute("ALTER TABLE chapter DROP COLUMN title_pt")
    conn.commit()
    work_columns = {r["name"] for r in conn.execute("PRAGMA table_info(work)")}
    chapter_columns = {r["name"] for r in conn.execute("PRAGMA table_info(chapter)")}
    assert "source_title" not in work_columns
    assert "title_pt" not in work_columns
    assert "chapters_incomplete" not in work_columns
    assert "title_pt" not in chapter_columns

    init_db(db_path)
    init_db(db_path)

    work_columns = [r["name"] for r in conn.execute("PRAGMA table_info(work)")]
    chapter_columns = [r["name"] for r in conn.execute("PRAGMA table_info(chapter)")]
    assert work_columns.count("source_title") == 1
    assert work_columns.count("title_pt") == 1
    assert work_columns.count("chapters_incomplete") == 1
    assert chapter_columns.count("title_pt") == 1


def test_init_db_rebuilds_discovery_when_target_language_was_required(
    db_path: Path,
) -> None:
    """Older DBs used NOT NULL ja/ko; visits are disposable, so rebuild the family."""
    conn = connect(db_path)
    conn.executescript(
        """
        DROP TABLE IF EXISTS discovery_site;
        DROP TABLE IF EXISTS discovery_selection;
        DROP TABLE IF EXISTS discovery_candidate;
        DROP TABLE IF EXISTS discovery;
        CREATE TABLE discovery (
            id              TEXT PRIMARY KEY,
            typed_title     TEXT NOT NULL,
            target_language TEXT NOT NULL CHECK (target_language IN ('ja', 'ko')),
            outcome         TEXT NOT NULL CHECK (
                outcome IN ('single', 'ambiguous', 'unrecognized',
                            'no_published_title', 'empty_title')
            ),
            prompt_version  TEXT
        );
        CREATE TABLE discovery_candidate (
            id             TEXT PRIMARY KEY,
            discovery_id   TEXT NOT NULL REFERENCES discovery (id) ON DELETE CASCADE,
            original_title TEXT NOT NULL,
            UNIQUE (id, discovery_id)
        );
        CREATE TABLE discovery_selection (
            discovery_id TEXT PRIMARY KEY REFERENCES discovery (id) ON DELETE CASCADE,
            candidate_id TEXT NOT NULL,
            searched_at  TEXT,
            FOREIGN KEY (candidate_id, discovery_id)
                REFERENCES discovery_candidate (id, discovery_id) ON DELETE CASCADE
        );
        CREATE TABLE discovery_site (
            discovery_id TEXT NOT NULL REFERENCES discovery (id) ON DELETE CASCADE,
            rank         INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 10),
            title        TEXT NOT NULL,
            url          TEXT NOT NULL,
            snippet      TEXT,
            PRIMARY KEY (discovery_id, rank)
        );
        INSERT INTO discovery VALUES ('old', 't', 'ja', 'single', 'title_identify_v1');
        """
    )
    conn.commit()
    sql_before = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'discovery'"
    ).fetchone()["sql"]
    assert "target_language TEXT NOT NULL CHECK (target_language IN ('ja', 'ko'))" in sql_before

    init_db(db_path)
    init_db(db_path)

    sql_after = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'discovery'"
    ).fetchone()["sql"]
    assert "target_language TEXT NOT NULL CHECK" not in sql_after
    assert conn.execute("SELECT COUNT(*) FROM discovery").fetchone()[0] == 0
    conn.execute("INSERT INTO discovery VALUES ('d1', 'title', NULL, 'single', NULL)")
    conn.commit()


def test_discovery_does_not_touch_works(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO discovery VALUES ('d1', 't', 'ja', 'single', NULL)")
    assert db.execute("SELECT COUNT(*) FROM work").fetchone()[0] == 0


def test_discovery_store_allows_null_language_and_prompt_version(db: sqlite3.Connection) -> None:
    from app.persistence import discovery as store

    created = store.create(
        db,
        typed_title="Rodya the hammer",
        target_language=None,
        outcome="single",
        prompt_version=None,
        candidate_titles=["鉄槌のロージャ"],
    )
    db.commit()
    loaded = store.get(db, created.id)
    assert loaded is not None
    assert loaded.target_language is None
    assert loaded.prompt_version is None
    assert loaded.searched is False
    assert [c.original_title for c in loaded.candidates] == ["鉄槌のロージャ"]


# --------------------------------------------------------------- prompts


def test_prompt_version_is_the_file_name() -> None:
    assert load_prompt(LITERARY).version == "literary_pt_v2"
    assert load_prompt("literary_pt_v1").version == "literary_pt_v1"
    assert load_prompt(TITLE_IDENTIFY).version == "title_identify_v1"
    assert load_prompt(TITLE_TRANSLATE).version == "title_translate_v1"


def test_title_prompt_is_separate_from_the_literary_prompt() -> None:
    assert load_prompt(TITLE_IDENTIFY).text != load_prompt(LITERARY).text
    assert load_prompt(TITLE_TRANSLATE).text != load_prompt(LITERARY).text


def test_title_translate_prompt_asks_for_literal_aligned_batch() -> None:
    text = load_prompt(TITLE_TRANSLATE).text
    assert "literal" in text.lower() or "literal e fiel" in text
    assert '"titles"' in text
    assert "mesmo número" in text or "mesma ordem" in text


def test_title_prompt_names_exactly_the_four_outcomes() -> None:
    text = load_prompt(TITLE_IDENTIFY).text
    for outcome in ("single", "ambiguous", "unrecognized", "no_published_title"):
        assert f"`{outcome}`" in text
    assert "empty_title" not in text  # an empty title never reaches the model


def test_literary_prompt_covers_glossary_and_forbids_literal_translation() -> None:
    text = load_prompt(LITERARY).text
    assert "## Glossário" in text
    assert "ao pé da letra" in text
    assert "original_shown" in text


def test_literary_pt_v2_requires_first_occurrence_original_when_not_shown() -> None:
    text = load_prompt("literary_pt_v2").text
    assert "original_shown=false" in text
    assert "deve" in text.lower() or "**deve**" in text
    assert "primeira ocorrência" in text
    assert "nunca mostre a forma original de novo" in text
    # v1 stays shipped and softer ("pode"); v2 must not edit it in place.
    v1 = load_prompt("literary_pt_v1").text
    assert "você pode mostrar a forma original" in v1
    assert v1 != text


def test_literary_prompt_pins_content_and_paragraph_fidelity() -> None:
    text = load_prompt(LITERARY).text
    assert "Reformule a construção, nunca o conteúdo. Cada frase da origem tem de aparecer na tradução." in text
    assert "Não omita nada." in text
    assert "Não acrescente nada." in text
    assert "exatamente o mesmo número de parágrafos" in text


# ----------------------------------------------------------------- fakes


def test_fake_llm_replays_queue_and_records_calls() -> None:
    llm = FakeLlm(["one"])
    llm.queue("two")
    assert llm.complete(system="s", user="u") == "one"
    assert llm.complete(system="s2", user="u2") == "two"
    assert [(c.system, c.user) for c in llm.calls] == [("s", "u"), ("s2", "u2")]


def test_fake_llm_fails_loudly_when_called_unexpectedly() -> None:
    with pytest.raises(LlmError):
        FakeLlm().complete(system="s", user="u")


def test_fake_llm_can_fail_on_demand() -> None:
    llm = FakeLlm()
    llm.fail_next()
    with pytest.raises(LlmError):
        llm.complete(system="s", user="u")


def test_fake_search_limits_results_and_can_fail() -> None:
    results = [SearchResult(title=f"t{i}", url=f"https://x.test/{i}") for i in range(12)]
    search = FakeWebSearch(results)
    assert len(search.search("q novel", limit=10)) == 10
    assert search.queries == ["q novel"]
    with pytest.raises(SearchError):
        FakeWebSearch(error=SearchError("down")).search("q")


def test_fake_fetch_serves_known_pages_and_rejects_unknown() -> None:
    fetch = FakePageFetch({"https://x.test/a": "<html></html>"})
    assert fetch.fetch("https://x.test/a").html == "<html></html>"
    with pytest.raises(FetchError):
        fetch.fetch("https://x.test/other")
    assert fetch.fetched == ["https://x.test/a", "https://x.test/other"]


# ------------------------------------------------------------------ app


def test_unknown_route_answers_json_error_with_code_and_message(client: TestClient) -> None:
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Not Found"}


def test_unsupported_method_is_invalid_request_not_not_found(app: FastAPI) -> None:
    @app.get("/only-get")
    def only_get() -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        response = client.post("/only-get")
    assert response.status_code == 405
    assert response.json()["code"] == "invalid_request"
    assert "GET" in response.headers["allow"]


def test_api_error_validation_and_unexpected_errors_share_one_shape(app: FastAPI) -> None:
    from pydantic import BaseModel

    class Body(BaseModel):
        n: int

    @app.get("/boom/api-error")
    def api_error() -> None:
        raise ApiError(422, "no_chapters", "Sem capítulos.")

    @app.post("/boom/validation")
    def validation(body: Body) -> None: ...

    @app.get("/boom/unexpected")
    def unexpected() -> None:
        raise RuntimeError("secret detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.get("/boom/api-error")
        assert (r.status_code, r.json()) == (422, {"code": "no_chapters", "message": "Sem capítulos."})

        r = client.post("/boom/validation", json={"n": "x"})
        assert r.status_code == 422
        assert set(r.json()) == {"code", "message"}
        assert r.json()["code"] == "invalid_request"

        r = client.get("/boom/unexpected")
        assert r.status_code == 500
        assert r.json() == {"code": "internal_error", "message": "Erro interno."}
        assert "secret" not in r.text


def test_startup_creates_the_database_with_every_table(tmp_path: Path) -> None:
    from app.main import create_app

    db_file = tmp_path / "nested" / "fresh.sqlite3"
    settings = Settings(_env_file=None, database_path=db_file)
    with TestClient(create_app(settings)):
        pass
    tables = {
        r["name"]
        for r in connect(db_file).execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"reader_preference", "work", "chapter", "chapter_source", "reading",
            "glossary_entry", "reading_position", "discovery", "discovery_candidate",
            "discovery_selection", "discovery_site"} <= tables


def test_cors_allows_the_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/api/anything",
        headers={"Origin": TEST_ORIGIN, "Access-Control-Request-Method": "PUT"},
    )
    assert response.headers["access-control-allow-origin"] == TEST_ORIGIN


def test_cors_allows_loopback_alias_by_default() -> None:
    """Vite prints both localhost and 127.0.0.1; browsers treat them as different origins."""
    from app.main import create_app

    app = create_app(Settings(_env_file=None))
    with TestClient(app) as loopback_client:
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            response = loopback_client.options(
                "/api/preferences",
                headers={"Origin": origin, "Access-Control-Request-Method": "PUT"},
            )
            assert response.headers["access-control-allow-origin"] == origin


def test_cors_refuses_other_origins(client: TestClient) -> None:
    response = client.options(
        "/api/anything",
        headers={"Origin": "http://evil.test", "Access-Control-Request-Method": "PUT"},
    )
    assert "access-control-allow-origin" not in response.headers
    response = client.get("/api/nope", headers={"Origin": "http://evil.test"})
    assert "access-control-allow-origin" not in response.headers


def test_settings_default_origin_and_no_wildcard() -> None:
    assert Settings(_env_file=None).cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    assert Settings(_env_file=None, frontend_origins="http://a.test/, http://b.test").cors_origins == [
        "http://a.test",
        "http://b.test",
    ]
    with pytest.raises(ValueError):
        Settings(_env_file=None, frontend_origins="*")
