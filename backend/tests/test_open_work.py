"""Open a work from an address: chapter order, and the errors that create no work.

No network: pages are served by the in-memory ``FakePageFetch``.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.providers.fakes import FakePageFetch
from app.providers.ports import FetchedPage

URL = "https://novels.test/series/rodya-the-hammer"


def link(href: str, text: str) -> str:
    return f'<a href="{href}">{text}</a>'


def page(*parts: str) -> str:
    return f"<html><body>{''.join(parts)}</body></html>"


def chapters_page(*numbers: int, prefix: str = "/series/rodya/chapter-") -> str:
    return page(
        "<h1>Rodya the Hammer</h1>",
        *(link(f"{prefix}{n}", f"Chapter {n}") for n in numbers),
    )


def post(client: TestClient, source_url: str):
    return client.post("/api/works", json={"source_url": source_url})


def works_count(db: sqlite3.Connection) -> int:
    return db.execute("SELECT COUNT(*) FROM work").fetchone()[0]


def chapters_count(db: sqlite3.Connection) -> int:
    return db.execute("SELECT COUNT(*) FROM chapter").fetchone()[0]


# ------------------------------------------------------------ chapter order


def test_lists_the_chapters_in_the_order_of_the_page(
    client: TestClient, fetch: FakePageFetch
) -> None:
    # Newest first, as many sites list them: the page order wins, not a sort.
    fetch.pages[URL] = chapters_page(12, 11, 10)

    response = post(client, URL)

    assert response.status_code == 200
    body = response.json()
    assert body["source_url"] == URL
    assert body["already_existed"] is False
    assert [(c["order_index"], c["title"]) for c in body["chapters"]] == [
        (0, "Chapter 12"),
        (1, "Chapter 11"),
        (2, "Chapter 10"),
    ]
    assert all(c["id"] for c in body["chapters"])


def test_stores_the_resolved_chapter_address_and_a_zero_based_unique_order(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[URL] = chapters_page(1, 2, 3)

    work_id = post(client, URL).json()["id"]

    rows = db.execute(
        "SELECT order_index, source_url, title FROM chapter WHERE work_id = ? ORDER BY order_index",
        (work_id,),
    ).fetchall()
    assert [tuple(r) for r in rows] == [
        (0, "https://novels.test/series/rodya/chapter-1", "Chapter 1"),
        (1, "https://novels.test/series/rodya/chapter-2", "Chapter 2"),
        (2, "https://novels.test/series/rodya/chapter-3", "Chapter 3"),
    ]


def test_fetches_only_the_submitted_page(client: TestClient, fetch: FakePageFetch) -> None:
    fetch.pages[URL] = chapters_page(1, 2, 3)

    post(client, URL)

    assert fetch.fetched == [URL]


def test_drops_links_that_are_not_chapters_of_the_work(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[URL] = page(
        "<header>",
        link("/", "Home"),
        link("/series/rodya/chapter-1", "Start reading"),
        "</header>",
        '<nav class="site-menu">',
        link("/genres/fantasy", "Fantasy"),
        link("/rankings", "Rankings"),
        "</nav>",
        link("mailto:editor@novels.test", "Contact"),
        link("javascript:void(0)", "Open"),
        link("#comments", "Jump to comments"),
        '<a href="/series/rodya/chapter-9"></a>',
        link("/series/rodya/chapter-1", "Chapter 1"),
        link("/series/rodya/chapter-2", "Chapter 2"),
        link("/series/rodya/chapter-3", "Chapter 3"),
        '<div class="comments">',
        link("/series/rodya/comments/55", "Great chapter!"),
        link("/series/rodya/comments/56", "More please"),
        link("/series/rodya/comments/57", "Thanks"),
        "</div>",
        '<aside class="related">',
        link("/series/other-novel/chapter-1", "Another novel, chapter 1"),
        link("/series/other-novel/chapter-2", "Another novel, chapter 2"),
        "</aside>",
        "<footer>",
        link("/terms", "Terms"),
        link("/privacy", "Privacy"),
        "</footer>",
    )

    response = post(client, URL)

    assert response.status_code == 200
    assert [c["title"] for c in response.json()["chapters"]] == [
        "Chapter 1",
        "Chapter 2",
        "Chapter 3",
    ]


def test_resolves_relative_links_against_the_final_address_after_a_redirect(
    client: TestClient, providers
) -> None:
    class Redirecting:
        def fetch(self, url: str) -> FetchedPage:
            return FetchedPage(
                url="https://mirror.test/novel/",
                html=page(link("1", "One"), link("2", "Two")),
            )

    providers.fetch = Redirecting()

    response = post(client, URL)

    assert response.status_code == 200
    assert response.json()["source_url"] == URL
    chapters = response.json()["chapters"]
    assert [c["title"] for c in chapters] == ["One", "Two"]


# ------------------------------------------------------------ no work created


@pytest.mark.parametrize(
    "html",
    [
        "<html><body><p>Only text, no links.</p></body></html>",
        page(
            "<nav>", link("/a/1", "Menu 1"), link("/a/2", "Menu 2"), "</nav>",
            '<div class="comments">',
            link("/c/1", "Nice"), link("/c/2", "Cool"), link("/c/3", "Hm"),
            "</div>",
            "<footer>", link("/terms", "Terms"), "</footer>",
        ),
        # One chapter-looking link is not a sequence of chapters.
        page("<p>" + "Long body of the page. " * 40 + "</p>", link("/series/x/chapter-1", "Chapter 1")),
        # Pagination of the same page is not a chapter list.
        page(link(URL + "?page=2", "2"), link(URL + "?page=3", "3"), link(URL + "?page=4", "4")),
    ],
    ids=["no-links", "chrome-only", "single-link", "pagination"],
)
def test_a_page_without_a_chapter_sequence_is_no_chapters_and_no_work(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection, html: str
) -> None:
    fetch.pages[URL] = html

    response = post(client, URL)

    assert response.status_code == 422
    assert response.json()["code"] == "no_chapters"
    assert response.json()["message"]
    assert works_count(db) == 0
    assert chapters_count(db) == 0
    assert client.get("/api/works").json() == []


@pytest.mark.parametrize(
    "source_url",
    [
        "",
        "   ",
        "not a url",
        "novels.test/series",
        "ftp://novels.test/series",
        "javascript:alert(1)",
        "http://",
        "https:///path",
        "https://exa mple.test/x",
        "https://user:secret@novels.test/series",
        "https://user@novels.test/series",
        "https://:secret@novels.test/series",
        "https://novels.test/" + "a" * 3000,
    ],
)
def test_an_empty_or_malformed_address_is_invalid_url_and_nothing_is_fetched(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection, source_url: str
) -> None:
    response = post(client, source_url)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_url"
    assert fetch.fetched == []
    assert works_count(db) == 0


def test_a_missing_address_field_is_a_422_json_error(client: TestClient) -> None:
    response = client.post("/api/works", json={})

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


def test_an_unreachable_page_is_502_and_no_work(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    response = post(client, "https://down.test/series")

    assert response.status_code == 502
    assert response.json()["code"] == "unreachable"
    assert works_count(db) == 0
    assert client.get("/api/works").json() == []


def test_the_default_providers_wire_the_real_page_fetcher(settings) -> None:
    from app.deps import default_providers
    from app.providers.fetch import HttpPageFetch

    assert isinstance(default_providers(settings).fetch, HttpPageFetch)


# ------------------------------------------------------------ same address


def test_the_same_address_is_the_same_work(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[URL] = chapters_page(1, 2, 3)

    first = post(client, URL).json()
    second = post(client, URL).json()

    assert first["already_existed"] is False
    assert second["already_existed"] is True
    assert second["id"] == first["id"]
    assert second["chapters"] == first["chapters"]
    assert works_count(db) == 1
    assert chapters_count(db) == 3
    assert fetch.fetched == [URL]  # the work already exists: the host is not asked again


@pytest.mark.parametrize(
    "variant",
    ["HTTPS://Novels.TEST/series/rodya-the-hammer", URL + "#top", "  " + URL + "  "],
)
def test_cosmetic_variants_of_an_address_are_the_same_work(
    client: TestClient, fetch: FakePageFetch, variant: str
) -> None:
    fetch.pages[URL] = chapters_page(1, 2)

    first = post(client, URL).json()
    again = post(client, variant).json()

    assert again["already_existed"] is True
    assert again["id"] == first["id"]


# ------------------------------------------------------------ shelf and work


def test_the_shelf_lists_every_opened_work(client: TestClient, fetch: FakePageFetch) -> None:
    other = "https://novels.test/series/other"
    fetch.pages[URL] = chapters_page(1, 2)
    fetch.pages[other] = chapters_page(1, 2, prefix="/series/other/chapter-")
    assert client.get("/api/works").json() == []

    first = post(client, URL).json()
    second = post(client, other).json()

    shelf = client.get("/api/works").json()
    assert {w["id"] for w in shelf} == {first["id"], second["id"]}
    assert {w["source_url"] for w in shelf} == {URL, other}
    assert all("chapters" not in w for w in shelf)


def test_get_work_returns_the_chapters_in_order(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[URL] = chapters_page(3, 2, 1)
    opened = post(client, URL).json()

    response = client.get(f"/api/works/{opened['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == opened["id"]
    assert body["source_url"] == URL
    assert body["already_existed"] is True
    assert body["chapters"] == opened["chapters"]
    assert [c["order_index"] for c in body["chapters"]] == [0, 1, 2]


def test_get_work_that_does_not_exist_is_404(client: TestClient) -> None:
    response = client.get("/api/works/missing")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


# ------------------------------------------- embedded chapters / incomplete


def _kakuyomu_page(*, anchors: int, embedded: int, declared: int | None) -> str:
    import json

    links = "".join(
        f'<a href="/works/100/episodes/{1000 + i}">第{i}話</a>' for i in range(1, anchors + 1)
    )
    episodes = [
        {
            "id": str(1000 + i),
            "title": f"第{i}話",
            "publishedAt": f"2020-01-{i:02d}T00:00:00Z",
        }
        for i in range(1, embedded + 1)
    ]
    payload: dict = {"work": {"episodes": episodes}}
    if declared is not None:
        payload["work"]["publicEpisodeCount"] = declared
    script = f'<script type="application/json">{json.dumps(payload, ensure_ascii=False)}</script>'
    return f"<html><body><h1>Work</h1>{links}{script}</body></html>"


KAKUYOMU = "https://kakuyomu.test/works/100"


def test_open_includes_embedded_episodes_and_incomplete_flag(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=8, declared=160)

    body = post(client, KAKUYOMU).json()

    assert body["chapters_incomplete"] is True
    assert [c["title"] for c in body["chapters"]] == [f"第{i}話" for i in range(1, 9)]
    assert fetch.fetched == [KAKUYOMU]


def test_reopen_merges_new_urls_keeps_title_pt_and_does_not_delete(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=7, declared=160)
    first = post(client, KAKUYOMU).json()
    work_id = first["id"]
    first_ids = {c["id"] for c in first["chapters"]}
    # Simulate a translated title on the first chapter.
    db.execute(
        "UPDATE chapter SET title_pt = 'Capítulo um' WHERE id = ?",
        (first["chapters"][0]["id"],),
    )
    db.execute("UPDATE work SET chapters_incomplete = 1 WHERE id = ?", (work_id,))
    db.commit()
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=9, declared=160)
    fetch.fetched.clear()

    second = post(client, KAKUYOMU).json()

    assert second["id"] == work_id
    assert second["already_existed"] is True
    assert len(second["chapters"]) == 9
    assert second["chapters"][0]["title_pt"] == "Capítulo um"
    assert first_ids <= {c["id"] for c in second["chapters"]}
    assert [c["order_index"] for c in second["chapters"]] == list(range(9))
    assert fetch.fetched == [KAKUYOMU]


def test_complete_list_does_not_refetch_on_reopen(
    client: TestClient, fetch: FakePageFetch
) -> None:
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=7, declared=None)
    post(client, KAKUYOMU)
    fetch.fetched.clear()

    again = post(client, KAKUYOMU).json()

    assert again["already_existed"] is True
    assert again["chapters_incomplete"] is False
    assert fetch.fetched == []


def test_null_incomplete_refetches_once(
    client: TestClient, fetch: FakePageFetch, db: sqlite3.Connection
) -> None:
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=7, declared=None)
    work_id = post(client, KAKUYOMU).json()["id"]
    db.execute("UPDATE work SET chapters_incomplete = NULL WHERE id = ?", (work_id,))
    db.commit()
    fetch.pages[KAKUYOMU] = _kakuyomu_page(anchors=7, embedded=8, declared=None)
    fetch.fetched.clear()

    body = post(client, KAKUYOMU).json()

    assert len(body["chapters"]) == 8
    assert body["chapters_incomplete"] is False
    assert fetch.fetched == [KAKUYOMU]
