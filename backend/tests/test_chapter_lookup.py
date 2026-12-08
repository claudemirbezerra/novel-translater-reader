"""POST /api/chapter-requests: find a chapter on the opened page without inventing URLs."""

import sqlite3

from fastapi.testclient import TestClient

from app.providers.fakes import FakePageFetch

URL = "https://novels.test/series/rodya-the-hammer"
NO_CHAPTERS_URL = "https://novels.test/series/empty-page"
INCOMPLETE_URL = "https://novels.test/series/incomplete"


def link(href: str, text: str) -> str:
    return f'<a href="{href}">{text}</a>'


def page(*parts: str) -> str:
    return f"<html><body>{''.join(parts)}</body></html>"


def numbered_page(*numbers: int, prefix: str = "/series/rodya/chapter-") -> str:
    return page(
        "<h1>Rodya the Hammer</h1>",
        *(link(f"{prefix}{n}", f"第{n}話") for n in numbers),
    )


def unnumbered_page(*titles: str, prefix: str = "/series/rodya/chapter-") -> str:
    return page(
        "<h1>Rodya the Hammer</h1>",
        *(link(f"{prefix}{i + 1}", title) for i, title in enumerate(titles)),
    )


def request_chapter(
    client: TestClient,
    *,
    query: str,
    work_id: str | None = None,
    source_url: str | None = None,
):
    body: dict = {"query": query}
    if work_id is not None:
        body["work_id"] = work_id
    if source_url is not None:
        body["source_url"] = source_url
    return client.post("/api/chapter-requests", json=body)


def open_work(client: TestClient, source_url: str) -> dict:
    return client.post("/api/works", json={"source_url": source_url}).json()


def chapters_count(db: sqlite3.Connection) -> int:
    return db.execute("SELECT COUNT(*) FROM chapter").fetchone()[0]


def works_count(db: sqlite3.Connection) -> int:
    return db.execute("SELECT COUNT(*) FROM work").fetchone()[0]


def test_query_12_matches_title_第12話(client: TestClient, fetch: FakePageFetch) -> None:
    fetch.pages[URL] = numbered_page(10, 11, 12, 13)
    work = open_work(client, URL)
    fetch.fetched.clear()

    response = request_chapter(client, query="12", work_id=work["id"])

    assert response.status_code == 200
    body = response.json()
    titles = [m["title"] for m in body["matches"]]
    assert "第12話" in titles
    assert body.get("message") is None
    assert fetch.fetched == []


def test_title_number_and_position_pointing_at_different_chapters_both_return(
    client: TestClient, fetch: FakePageFetch
) -> None:
    # Position 1 is 第12話; the title-number 12 is that same first item.
    # Position 12 would be a different chapter when the list has 12+ items listed
    # out of numeric order: title "第12話" is first, while 1-based position 12 is last.
    fetch.pages[URL] = numbered_page(12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
    work = open_work(client, URL)

    response = request_chapter(client, query="12", work_id=work["id"])

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 2
    by_title = {m["title"]: m for m in matches}
    assert "第12話" in by_title
    assert "第11話" in by_title  # 1-based position 12
    assert by_title["第12話"]["id"] != by_title["第11話"]["id"]


def test_999_returns_empty_matches_message_and_no_new_chapters(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[URL] = numbered_page(1, 2, 3)
    work = open_work(client, URL)
    before = chapters_count(db)
    fetch.fetched.clear()

    response = request_chapter(client, query="999", work_id=work["id"])

    assert response.status_code == 200
    body = response.json()
    assert body["matches"] == []
    assert "não está nesta página" in body["message"]
    assert chapters_count(db) == before
    assert "work" not in body or body.get("work") is None


def test_blank_or_whitespace_query_is_400_and_does_not_fetch(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[URL] = numbered_page(1, 2, 3)
    work = open_work(client, URL)
    fetch.fetched.clear()

    for query in ("", "   ", "\t\n"):
        response = request_chapter(client, query=query, work_id=work["id"])
        assert response.status_code == 400, query
        assert response.json()["code"] == "invalid_request"
    assert fetch.fetched == []


def test_source_url_no_match_does_not_insert_a_work(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[NO_CHAPTERS_URL] = page("<h1>Empty</h1><p>No list here.</p>")
    # Opening would be no_chapters; chapter request with same URL also finds nothing.
    open_response = client.post("/api/works", json={"source_url": NO_CHAPTERS_URL})
    assert open_response.status_code == 422
    assert open_response.json()["code"] == "no_chapters"
    assert works_count(db) == 0
    fetch.fetched.clear()

    response = request_chapter(client, query="12", source_url=NO_CHAPTERS_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["matches"] == []
    assert "não está nesta página" in body["message"]
    assert body.get("work") is None
    assert works_count(db) == 0
    assert chapters_count(db) == 0
    assert fetch.fetched == [NO_CHAPTERS_URL]


def test_source_url_match_inserts_work_only_with_real_chapters(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    # Page that extract_chapter_links would normally reject as "no_chapters" if anchors
    # alone are too few is not the case here — we need chapters the page identifies.
    # A full list that open_work would accept, used via source_url after a prior no_chapters
    # is a different address; here we request against a page that has real chapters.
    fetch.pages[URL] = numbered_page(1, 2, 12)
    assert works_count(db) == 0

    response = request_chapter(client, query="12", source_url=URL)

    assert response.status_code == 200
    body = response.json()
    assert len(body["matches"]) >= 1
    assert any(m["title"] == "第12話" for m in body["matches"])
    assert body["work"] is not None
    assert body["work"]["source_url"] == URL
    assert works_count(db) == 1
    assert chapters_count(db) == 3
    assert all(c["title"].startswith("第") for c in body["work"]["chapters"])


def test_lookup_fetches_only_the_work_source_url(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[INCOMPLETE_URL] = numbered_page(
        1, 2, 3, prefix="/series/incomplete/chapter-"
    )
    # Force incomplete so a lookup refetches the same source_url.
    work = open_work(client, INCOMPLETE_URL)
    db.execute("UPDATE work SET chapters_incomplete = 1 WHERE id = ?", (work["id"],))
    db.commit()
    other = "https://novels.test/series/other"
    fetch.pages[other] = numbered_page(1, 2, prefix="/series/other/chapter-")
    fetch.pages[INCOMPLETE_URL] = numbered_page(
        1, 2, 3, 12, prefix="/series/incomplete/chapter-"
    )
    fetch.fetched.clear()

    response = request_chapter(client, query="12", work_id=work["id"])

    assert response.status_code == 200
    assert any(m["title"] == "第12話" for m in response.json()["matches"])
    assert fetch.fetched == [INCOMPLETE_URL]
    assert other not in fetch.fetched


def test_unknown_work_id_is_404(client: TestClient) -> None:
    response = request_chapter(client, query="12", work_id="missing")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_exactly_one_of_work_id_or_source_url_required(client: TestClient) -> None:
    both = request_chapter(
        client, query="12", work_id="w1", source_url="https://novels.test/x"
    )
    neither = client.post("/api/chapter-requests", json={"query": "12"})
    assert both.status_code == 400
    assert both.json()["code"] == "invalid_request"
    assert neither.status_code == 400
    assert neither.json()["code"] == "invalid_request"


def test_invalid_source_url_is_422_and_creates_no_work(
    client: TestClient, db: sqlite3.Connection
) -> None:
    response = request_chapter(client, query="12", source_url="not-a-url")
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_url"
    assert works_count(db) == 0


def test_unreachable_source_url_is_502_and_creates_no_work(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    # FakePageFetch raises when the URL is absent from pages.
    response = request_chapter(
        client, query="12", source_url="https://novels.test/missing-host"
    )
    assert response.status_code == 502
    assert response.json()["code"] == "unreachable"
    assert works_count(db) == 0
    assert chapters_count(db) == 0


def test_unnumbered_titles_match_1_based_position(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[URL] = unnumbered_page("Prólogo", "O martelo", "A forja")
    work = open_work(client, URL)

    response = request_chapter(client, query="2", work_id=work["id"])

    assert response.status_code == 200
    matches = response.json()["matches"]
    assert len(matches) == 1
    assert matches[0]["title"] == "O martelo"
    assert matches[0]["order_index"] == 1
