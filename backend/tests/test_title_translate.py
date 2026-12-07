"""Title extraction and literal title_pt fill on open/get (US1).

No live model: FakeLlm / FakeLanguageId / FakePageFetch only.
"""

import json

from fastapi.testclient import TestClient

from app.domain.work_title import extract_source_title
from app.providers.fakes import FakeLanguageId, FakeLlm, FakePageFetch

URL = "https://novels.test/series/rodya-the-hammer"


def link(href: str, text: str) -> str:
    return f'<a href="{href}">{text}</a>'


def chapters_html(
    *numbers: int,
    head: str = "",
    h1: str = "ロディヤ・ザ・ハンマー",
) -> str:
    body = "".join(
        [
            f"<h1>{h1}</h1>" if h1 else "",
            *(link(f"/series/rodya/chapter-{n}", f"第{n}話") for n in numbers),
        ]
    )
    return f"<html><head>{head}</head><body>{body}</body></html>"


def titles_reply(*titles: str) -> str:
    return json.dumps({"titles": list(titles)}, ensure_ascii=False)


# ----------------------------------------------------------- extraction


def test_extract_prefers_og_title_then_title_then_h1() -> None:
    assert (
        extract_source_title(
            '<html><head><meta property="og:title" content="  Og Novel  ">'
            "<title>Doc Title</title></head><body><h1>H1 Novel</h1></body></html>"
        )
        == "Og Novel"
    )
    assert (
        extract_source_title(
            "<html><head><title>  Doc Title  </title></head><body><h1>H1</h1></body></html>"
        )
        == "Doc Title"
    )
    assert extract_source_title("<html><body><h1>  Só H1  </h1></body></html>") == "Só H1"
    assert extract_source_title("<html><body><p>sem título</p></body></html>") is None


# --------------------------------------------------------- open / get API


def test_open_work_fills_source_title_and_title_pt_from_llm(
    client: TestClient, fetch: FakePageFetch, llm: FakeLlm
) -> None:
    fetch.pages[URL] = chapters_html(
        1,
        2,
        head='<meta property="og:title" content="ロディヤ・ザ・ハンマー">',
        h1="",
    )
    llm.queue(
        titles_reply("Ródjia, o Martelo", "Capítulo 1", "Capítulo 2"),
    )

    body = client.post("/api/works", json={"source_url": URL}).json()

    assert body["source_title"] == "ロディヤ・ザ・ハンマー"
    assert body["title_pt"] == "Ródjia, o Martelo"
    assert [(c["title"], c["title_pt"]) for c in body["chapters"]] == [
        ("第1話", "Capítulo 1"),
        ("第2話", "Capítulo 2"),
    ]
    assert len(llm.calls) == 1


def test_portuguese_titles_passthrough_without_llm(
    client: TestClient, fetch: FakePageFetch, llm: FakeLlm, language: FakeLanguageId
) -> None:
    fetch.pages[URL] = chapters_html(
        1,
        2,
        head="<title>Ródjia, o Martelo</title>",
        h1="",
    )
    language.portuguese_texts = {"Ródjia, o Martelo", "Capítulo 1", "Capítulo 2"}
    # Rewrite chapter link titles to Portuguese for this page.
    fetch.pages[URL] = (
        "<html><head><title>Ródjia, o Martelo</title></head><body>"
        '<a href="/series/rodya/chapter-1">Capítulo 1</a>'
        '<a href="/series/rodya/chapter-2">Capítulo 2</a>'
        "</body></html>"
    )

    body = client.post("/api/works", json={"source_url": URL}).json()

    assert body["title_pt"] == "Ródjia, o Martelo"
    assert [c["title_pt"] for c in body["chapters"]] == ["Capítulo 1", "Capítulo 2"]
    assert llm.calls == []


def test_llm_failure_leaves_title_pt_null_but_open_still_200(
    client: TestClient, fetch: FakePageFetch, llm: FakeLlm
) -> None:
    fetch.pages[URL] = chapters_html(1, 2, head="<title>Rodya the Hammer</title>", h1="")
    llm.fail_next("rate limited")

    response = client.post("/api/works", json={"source_url": URL})

    assert response.status_code == 200
    body = response.json()
    assert body["source_title"] == "Rodya the Hammer"
    assert body["title_pt"] is None
    assert all(c["title_pt"] is None for c in body["chapters"])
    assert [c["title"] for c in body["chapters"]] == ["第1話", "第2話"]


def test_get_work_fills_missing_title_pt(
    client: TestClient, fetch: FakePageFetch, llm: FakeLlm, db
) -> None:
    fetch.pages[URL] = chapters_html(1, 2, head="<title>Rodya the Hammer</title>", h1="")
    llm.fail_next("down")
    work_id = client.post("/api/works", json={"source_url": URL}).json()["id"]
    assert client.get(f"/api/works/{work_id}").json()["title_pt"] is None

    llm.queue(titles_reply("Ródjia, o Martelo", "Capítulo 1", "Capítulo 2"))
    body = client.get(f"/api/works/{work_id}").json()

    assert body["title_pt"] == "Ródjia, o Martelo"
    assert [c["title_pt"] for c in body["chapters"]] == ["Capítulo 1", "Capítulo 2"]


def test_chapter_reading_title_coalesces_to_title_pt(
    client: TestClient,
    fetch: FakePageFetch,
    llm: FakeLlm,
    language: FakeLanguageId,
    db,
) -> None:
    from app.persistence import works

    chapter_url = "https://novels.test/series/rodya/chapter-1"
    record = works.create(
        db,
        URL,
        [works.NewChapter(title="第1話", source_url=chapter_url)],
    )
    works.update_chapter_title_pt(db, record.chapters[0].id, "Capítulo 1")
    db.commit()
    fetch.pages[chapter_url] = (
        "<html><body><article>"
        "<p>Rodja walked into the forge.</p>"
        "<p>The hammer rang once against the anvil.</p>"
        "</article></body></html>"
    )
    language.portuguese = False
    llm.queue(
        json.dumps(
            {
                "paragraphs": [
                    "Ródjia entrou na forja.",
                    "O martelo ecoou uma vez contra a bigorna.",
                ],
                "glossary": [],
            },
            ensure_ascii=False,
        )
    )

    reading = client.get(f"/api/works/{record.id}/chapters/{record.chapters[0].id}").json()

    assert reading["title"] == "Capítulo 1"
    assert reading["title_pt"] == "Capítulo 1"
