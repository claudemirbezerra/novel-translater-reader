"""Read a chapter in Portuguese: literary prompt, glossary, Portuguese skip, empty.

No network and no live model: pages come from ``FakePageFetch``, language from
``FakeLanguageId``, and the model from ``FakeLlm``.
"""

import json
import sqlite3

from fastapi.testclient import TestClient

from app.persistence import works
from app.prompts import LITERARY, load_prompt
from app.providers.fakes import FakeLanguageId, FakeLlm, FakePageFetch

WORK_URL = "https://novels.test/series/rodya-the-hammer"
CHAPTER_URL = "https://novels.test/series/rodya/chapter-1"
CHAPTER_URL_2 = "https://novels.test/series/rodya/chapter-2"

SOURCE_TEXT = (
    "Rodja walked into the forge.\n\n"
    "The hammer rang once against the anvil."
)
PT_TEXT = (
    "Ródjia entrou na forja.\n\n"
    "O martelo ecoou uma vez contra a bigorna."
)


def _chapter_html(body: str) -> str:
    return (
        "<html><body>"
        "<header><a href='/'>Home</a></header>"
        f"<article><p>{body.split(chr(10)+chr(10))[0]}</p>"
        f"<p>{body.split(chr(10)+chr(10))[1] if chr(10)+chr(10) in body else ''}</p></article>"
        "<footer>© novels.test</footer>"
        "</body></html>"
    )


def _seed_work(db: sqlite3.Connection, *, chapters: int = 1) -> tuple[str, list[str]]:
    new = [
        works.NewChapter(title=f"Chapter {i}", source_url=f"https://novels.test/series/rodya/chapter-{i}")
        for i in range(1, chapters + 1)
    ]
    record = works.create(db, WORK_URL, new)
    db.commit()
    return record.id, [c.id for c in record.chapters]


def _model_json(
    paragraphs: list[str] | None = None,
    glossary: list[dict] | None = None,
) -> str:
    return json.dumps(
        {
            "paragraphs": paragraphs
            or [
                "Ródjia entrou na forja.",
                "O martelo ecoou uma vez contra a bigorna.",
            ],
            "glossary": glossary
            if glossary is not None
            else [
                {
                    "source_form": "Rodja",
                    "portuguese_form": "Ródjia",
                    "original_shown": True,
                }
            ],
        },
        ensure_ascii=False,
    )


def test_sends_literary_prompt_version_and_glossary_to_the_fake(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db, chapters=2)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False

    # Prior glossary entry for this work, so the user message must include it.
    db.execute(
        "INSERT INTO glossary_entry (work_id, source_form, portuguese_form, original_shown)"
        " VALUES (?, ?, ?, ?)",
        (work_id, "Hammer", "Martelo", 1),
    )
    db.commit()
    llm.queue(_model_json())

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == chapter_id
    assert body["work_id"] == work_id
    assert body["served_from_cache"] is False
    assert body["source_was_portuguese"] is False
    assert body["prompt_version"] == LITERARY
    assert body["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo ecoou uma vez contra a bigorna.",
    ]

    assert len(llm.calls) == 1
    call = llm.calls[0]
    prompt = load_prompt(LITERARY)
    assert call.system == prompt.text
    assert "## Glossário" in call.user
    assert "Hammer => Martelo | original_shown=true" in call.user
    assert "## Texto" in call.user
    assert "Rodja walked into the forge." in call.user


def test_portuguese_text_skips_the_model(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(PT_TEXT)
    language.portuguese = True
    llm.fail_next("must not be called")

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["source_was_portuguese"] is True
    assert body["prompt_version"] is None
    assert body["served_from_cache"] is False
    assert len(body["paragraphs"]) >= 1
    assert all("Ródjia" in p or "martelo" in p.lower() or "Martelo" in p for p in body["paragraphs"]) or any(
        "forja" in p.lower() for p in body["paragraphs"]
    )
    assert llm.calls == []


def test_empty_chapter_with_no_prior_reading_returns_chapter_empty(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = "<html><body><header>Nav</header><p></p></body></html>"
    language.portuguese = False

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 422
    assert response.json()["code"] == "chapter_empty"
    assert llm.calls == []
    assert db.execute("SELECT COUNT(*) FROM reading").fetchone()[0] == 0


def test_stores_glossary_entry_from_a_valid_model_answer(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())

    assert client.get(f"/api/works/{work_id}/chapters/{chapter_id}").status_code == 200

    row = db.execute(
        "SELECT portuguese_form, original_shown FROM glossary_entry"
        " WHERE work_id = ? AND source_form = ?",
        (work_id, "Rodja"),
    ).fetchone()
    assert row is not None
    assert row["portuguese_form"] == "Ródjia"
    assert row["original_shown"] == 1


def test_second_open_with_same_source_and_prompt_uses_cache_without_model(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    # Cache hit is the heart of US6, but US3 already stores a reading; this
    # assertion keeps the literary path from calling the model twice for the
    # same source in the same session.
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())

    first = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")
    assert first.status_code == 200
    assert first.json()["served_from_cache"] is False

    llm.fail_next("cache should prevent this call")
    second = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert second.status_code == 200
    assert second.json()["served_from_cache"] is True
    assert second.json()["paragraphs"] == first.json()["paragraphs"]
    assert len(llm.calls) == 1


def test_refresh_true_bypasses_cache_and_replaces_reading(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    first = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")
    assert first.status_code == 200
    assert first.json()["served_from_cache"] is False

    refreshed = [
        "Ródjia voltou à forja.",
        "O martelo ecoou de novo contra a bigorna.",
    ]
    llm.queue(_model_json(paragraphs=refreshed, glossary=[]))
    response = client.get(
        f"/api/works/{work_id}/chapters/{chapter_id}",
        params={"refresh": True},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["served_from_cache"] is False
    assert body["paragraphs"] == refreshed
    assert len(llm.calls) == 2
    again = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")
    assert again.json()["paragraphs"] == refreshed
    assert again.json()["served_from_cache"] is True


def test_refresh_failure_with_prior_keeps_warning(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    assert client.get(f"/api/works/{work_id}/chapters/{chapter_id}").status_code == 200

    llm.queue("not-json", "still-not-json")
    response = client.get(
        f"/api/works/{work_id}/chapters/{chapter_id}",
        params={"refresh": True},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["warning"]
    assert body["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo ecoou uma vez contra a bigorna.",
    ]


def test_refresh_failure_without_prior_is_502(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.fail_next("refresh failed cold")

    response = client.get(
        f"/api/works/{work_id}/chapters/{chapter_id}",
        params={"refresh": True},
    )

    assert response.status_code == 502
    assert response.json()["code"] == "unreachable"


def test_source_script_residue_answer_is_not_stored_as_success(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    leftover = (
        "ロッドジャは鍛冶屋に入った。"
        "ハンマーが金床に一度響いた。"
    )
    llm.queue(
        _model_json(paragraphs=[leftover, leftover], glossary=[]),
        _model_json(paragraphs=[leftover, leftover], glossary=[]),
    )

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code in (422, 502)
    assert db.execute("SELECT COUNT(*) FROM reading").fetchone()[0] == 0


def test_source_script_residue_keeps_prior_reading_with_warning(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    assert client.get(f"/api/works/{work_id}/chapters/{chapter_id}").status_code == 200

    leftover = (
        "ロッドジャは鍛冶屋に入った。"
        "ハンマーが金床に一度響いた。"
    )
    fetch.pages[CHAPTER_URL] = _chapter_html(
        "Rodja walked into the forge again.\n\nThe hammer rang twice against the anvil."
    )
    llm.queue(
        _model_json(paragraphs=[leftover, leftover], glossary=[]),
        _model_json(paragraphs=[leftover, leftover], glossary=[]),
    )

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["warning"]
    assert body["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo ecoou uma vez contra a bigorna.",
    ]


def test_rejected_model_answer_keeps_prior_reading_with_warning(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    assert client.get(f"/api/works/{work_id}/chapters/{chapter_id}").status_code == 200

    # Change the source so the cache misses, then return invalid JSON.
    fetch.pages[CHAPTER_URL] = _chapter_html(
        "Rodja walked into the forge again.\n\nThe hammer rang twice against the anvil."
    )
    llm.queue("this is not json", "this is still not json")

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["warning"]
    assert body["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo ecoou uma vez contra a bigorna.",
    ]
    assert len(llm.calls) == 3  # first success + two rejected retries


def test_rejected_model_answer_without_prior_reading_is_an_error(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue("not-json", "also-not-json")

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code in (422, 502)
    assert response.json()["code"] in ("chapter_empty", "unreachable", "internal_error", "invalid_request")
    assert len(llm.calls) == 2
    assert db.execute("SELECT COUNT(*) FROM reading").fetchone()[0] == 0


def test_generation_failed_502_logs_cause_and_keeps_friendly_message(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    caplog,
) -> None:
    import logging

    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.fail_next("provider down for diagnostics")

    with caplog.at_level(logging.ERROR, logger="app.api.chapters"):
        response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 502
    body = response.json()
    assert body["code"] == "unreachable"
    assert body["message"] == (
        "Não foi possível preparar a leitura deste capítulo agora. Tente de novo."
    )
    assert "provider down for diagnostics" not in body["message"]
    assert any("provider down for diagnostics" in record.getMessage() for record in caplog.records)
    assert any(record.exc_info for record in caplog.records)


def test_prior_reading_fallback_logs_warning_with_cause(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    caplog,
) -> None:
    import logging

    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())
    assert client.get(f"/api/works/{work_id}/chapters/{chapter_id}").status_code == 200

    fetch.pages[CHAPTER_URL] = _chapter_html(
        "Rodja walked into the forge again.\n\nThe hammer rang twice against the anvil."
    )
    llm.fail_next("transient model failure")

    with caplog.at_level(logging.WARNING, logger="app.domain.reading"):
        response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["warning"] == "A nova geração falhou; mantendo a leitura anterior."
    assert "transient model failure" not in (body["warning"] or "")
    assert any("transient model failure" in record.getMessage() for record in caplog.records)


def test_active_literary_prompt_is_v2() -> None:
    assert LITERARY == "literary_pt_v2"
    assert load_prompt(LITERARY).version == "literary_pt_v2"


def test_new_generation_stores_literary_pt_v2(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(_model_json())

    body = client.get(f"/api/works/{work_id}/chapters/{chapter_id}").json()

    assert body["prompt_version"] == "literary_pt_v2"
    assert body["served_from_cache"] is False
    stored = db.execute(
        "SELECT prompt_version FROM reading WHERE chapter_id = ?", (chapter_id,)
    ).fetchone()
    assert stored["prompt_version"] == "literary_pt_v2"
    assert llm.calls[0].system == load_prompt("literary_pt_v2").text


def test_literary_pt_v1_cache_is_served_when_source_hash_matches(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch,
) -> None:
    """Older v1 readings stay valid for the v1 cache key (source_hash + prompt_version)."""
    import hashlib

    from app.domain.extract_text import extract_main_text
    from app.persistence import reading as store
    from app.prompts import Prompt

    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    html = _chapter_html(SOURCE_TEXT)
    fetch.pages[CHAPTER_URL] = html
    language.portuguese = False

    text = extract_main_text(html)
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    store.upsert_source(
        db,
        chapter_id=chapter_id,
        text=text,
        content_hash=source_hash,
        is_portuguese=False,
    )
    store.upsert_reading(
        db,
        chapter_id=chapter_id,
        paragraphs=["Ródjia entrou na forja.", "O martelo ecoou uma vez contra a bigorna."],
        prompt_version="literary_pt_v1",
        source_hash=source_hash,
    )
    db.commit()

    v1 = load_prompt("literary_pt_v1")
    monkeypatch.setattr(
        "app.domain.reading.load_prompt",
        lambda _version: Prompt(version="literary_pt_v1", text=v1.text),
    )
    llm.fail_next("v1 cache must not call the model")

    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["served_from_cache"] is True
    assert body["prompt_version"] == "literary_pt_v1"
    assert llm.calls == []


def test_long_chapter_is_translated_in_paragraph_batches(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.domain.reading.PARAGRAPH_BATCH_SIZE", 2)

    source_paras = [f"Source paragraph {i}." for i in range(1, 6)]
    translated_paras = [f"Parágrafo traduzido {i}." for i in range(1, 6)]
    body = "\n\n".join(source_paras)
    fetch.pages[CHAPTER_URL] = (
        "<html><body><article>"
        + "".join(f"<p>{p}</p>" for p in source_paras)
        + "</article></body></html>"
    )
    language.portuguese = False

    llm.queue(
        _model_json(paragraphs=translated_paras[0:2], glossary=[]),
        _model_json(paragraphs=translated_paras[2:4], glossary=[]),
        _model_json(
            paragraphs=translated_paras[4:5],
            glossary=[
                {
                    "source_form": "Source",
                    "portuguese_form": "Fonte",
                    "original_shown": True,
                }
            ],
        ),
    )

    work_id, chapter_ids = _seed_work(db)
    chapter_id = chapter_ids[0]
    response = client.get(f"/api/works/{work_id}/chapters/{chapter_id}")

    assert response.status_code == 200
    assert response.json()["paragraphs"] == translated_paras
    assert len(llm.calls) == 3
    assert "Source paragraph 1." in llm.calls[0].user
    assert "Source paragraph 2." in llm.calls[0].user
    assert "Source paragraph 3." not in llm.calls[0].user
    assert "Source paragraph 5." in llm.calls[2].user
    assert body  # source assembled for the page

    row = db.execute(
        "SELECT portuguese_form FROM glossary_entry"
        " WHERE work_id = ? AND source_form = ?",
        (work_id, "Source"),
    ).fetchone()
    assert row["portuguese_form"] == "Fonte"


def test_batch_glossary_is_carried_into_later_batches(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.domain.reading.PARAGRAPH_BATCH_SIZE", 1)

    fetch.pages[CHAPTER_URL] = (
        "<html><body><article>"
        "<p>Rodja entered.</p><p>The hammer rang.</p>"
        "</article></body></html>"
    )
    language.portuguese = False
    llm.queue(
        _model_json(
            paragraphs=["Ródjia entrou."],
            glossary=[
                {
                    "source_form": "Rodja",
                    "portuguese_form": "Ródjia",
                    "original_shown": True,
                }
            ],
        ),
        _model_json(paragraphs=["O martelo soou."], glossary=[]),
    )

    work_id, chapter_ids = _seed_work(db)
    assert client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}").status_code == 200

    assert len(llm.calls) == 2
    assert "Rodja => Ródjia | original_shown=true" in llm.calls[1].user


def test_paragraph_batches_split_evenly() -> None:
    from app.domain.reading import _paragraph_batches

    assert _paragraph_batches(["a", "b", "c", "d", "e"], 2) == [
        ["a", "b"],
        ["c", "d"],
        ["e"],
    ]
    assert _paragraph_batches(["only"], 15) == [["only"]]


def test_rejected_batch_is_retried_once_then_succeeds(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue(
        _model_json(paragraphs=["só um parágrafo"], glossary=[]),
        _model_json(),
    )

    work_id, chapter_ids = _seed_work(db)
    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    assert response.json()["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo ecoou uma vez contra a bigorna.",
    ]
    assert len(llm.calls) == 2
    assert "exatamente 2 strings" in llm.calls[0].user


def test_batch_still_fails_after_validation_retries(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
) -> None:
    fetch.pages[CHAPTER_URL] = _chapter_html(SOURCE_TEXT)
    language.portuguese = False
    llm.queue("not-json", "still-not-json")

    work_id, chapter_ids = _seed_work(db)
    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 502
    assert len(llm.calls) == 2
    assert db.execute("SELECT COUNT(*) FROM reading").fetchone()[0] == 0


def test_conflicting_glossary_forms_across_batches_keep_first(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.domain.reading.PARAGRAPH_BATCH_SIZE", 1)

    fetch.pages[CHAPTER_URL] = (
        "<html><body><article>"
        "<p>Rodja entered.</p><p>Rodja left.</p>"
        "</article></body></html>"
    )
    language.portuguese = False
    llm.queue(
        _model_json(
            paragraphs=["Ródjia entrou."],
            glossary=[
                {
                    "source_form": "Rodja",
                    "portuguese_form": "Ródjia",
                    "original_shown": True,
                }
            ],
        ),
        _model_json(
            paragraphs=["Ródia saiu."],
            glossary=[
                {
                    "source_form": "Rodja",
                    "portuguese_form": "Ródia",
                    "original_shown": True,
                }
            ],
        ),
    )

    work_id, chapter_ids = _seed_work(db)
    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    assert response.json()["paragraphs"] == ["Ródjia entrou.", "Ródia saiu."]
    row = db.execute(
        "SELECT portuguese_form FROM glossary_entry"
        " WHERE work_id = ? AND source_form = ?",
        (work_id, "Rodja"),
    ).fetchone()
    assert row["portuguese_form"] == "Ródjia"


def test_length_rejected_batch_is_split_and_retried(
    client: TestClient,
    db: sqlite3.Connection,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.domain.reading.PARAGRAPH_BATCH_SIZE", 2)
    monkeypatch.setattr("app.domain.reading.BATCH_VALIDATION_ATTEMPTS", 1)

    source_paras = [
        "Rodja walked into the forge.",
        "The hammer rang once against the anvil.",
    ]
    fetch.pages[CHAPTER_URL] = (
        "<html><body><article>"
        + "".join(f"<p>{p}</p>" for p in source_paras)
        + "</article></body></html>"
    )
    language.portuguese = False

    # First call: too long for paragraph 0 → ValidationError → split.
    # Halves then succeed one paragraph each.
    too_long = (
        "Invented bulk text that has nothing to do with the forge walk and keeps "
        "going far past any reasonable expansion of the short source line here, "
        "adding still more filler so the length check rejects this paragraph hard."
    )
    llm.queue(
        _model_json(paragraphs=[too_long, "O martelo soou."], glossary=[]),
        _model_json(paragraphs=["Ródjia entrou na forja."], glossary=[]),
        _model_json(paragraphs=["O martelo soou."], glossary=[]),
    )

    work_id, chapter_ids = _seed_work(db)
    response = client.get(f"/api/works/{work_id}/chapters/{chapter_ids[0]}")

    assert response.status_code == 200
    assert response.json()["paragraphs"] == [
        "Ródjia entrou na forja.",
        "O martelo soou.",
    ]
    assert len(llm.calls) == 3


def test_chapter_of_another_work_is_not_found(
    client: TestClient, db: sqlite3.Connection
) -> None:
    work_a, chapters_a = _seed_work(db)
    other = works.create(
        db,
        "https://novels.test/series/other",
        [works.NewChapter(title="Other 1", source_url="https://novels.test/series/other/1")],
    )
    db.commit()

    response = client.get(f"/api/works/{work_a}/chapters/{other.chapters[0].id}")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert chapters_a  # seeded
