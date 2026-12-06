"""The search adapter, against a mocked HTTP transport. No network."""

import json

import httpx
import pytest

from app.providers.ports import SearchError
from app.providers.search import SerperWebSearch

URL = "https://google.serper.dev/search"


def adapter(handler) -> tuple[SerperWebSearch, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(recording))
    return SerperWebSearch(url=URL, api_key="secret-key", client=client), seen


def organic(n: int) -> list[dict]:
    return [
        {"title": f"T{i}", "link": f"https://s{i}.test/", "snippet": f"S{i}", "position": i}
        for i in range(1, n + 1)
    ]


def test_posts_the_query_with_the_key_and_reads_organic_results() -> None:
    search, seen = adapter(lambda r: httpx.Response(200, json={"organic": organic(3)}))

    results = search.search("ロディア novel", limit=10)

    assert len(seen) == 1  # the result pages are never opened
    request = seen[0]
    assert request.method == "POST"
    assert str(request.url) == URL
    assert request.headers["X-API-KEY"] == "secret-key"
    assert json.loads(request.read()) == {"q": "ロディア novel", "num": 10}
    assert [(r.title, r.url, r.snippet) for r in results] == [
        ("T1", "https://s1.test/", "S1"),
        ("T2", "https://s2.test/", "S2"),
        ("T3", "https://s3.test/", "S3"),
    ]


def test_limit_caps_the_results_and_is_sent_to_the_provider() -> None:
    search, seen = adapter(lambda r: httpx.Response(200, json={"organic": organic(15)}))

    results = search.search("q novel", limit=10)

    assert len(results) == 10
    assert json.loads(seen[0].read())["num"] == 10


def test_paid_ads_and_non_web_links_are_dropped_and_rank_order_is_kept() -> None:
    items = [
        {"title": "Ad flagged", "link": "https://ad1.test", "isAd": True},
        {"title": "Ad typed", "link": "https://ad2.test", "type": "ad"},
        {"title": "Sponsored", "link": "https://ad3.test", "sponsored": True},
        {"title": "Js", "link": "javascript:alert(1)"},
        {"title": "Mail", "link": "mailto:a@b.test"},
        {"title": "No link"},
        {"title": "", "link": "https://notitle.test"},
        {"title": "Real 1", "link": "https://real1.test", "snippet": "  "},
        {"title": "Real 2", "link": "http://real2.test"},
    ]
    search, _ = adapter(lambda r: httpx.Response(200, json={"organic": items, "ads": items[:1]}))

    results = search.search("q novel")

    assert [(r.title, r.url) for r in results] == [
        ("Real 1", "https://real1.test"),
        ("Real 2", "http://real2.test"),
    ]
    assert results[0].snippet is None  # blank snippet is not kept


def test_no_organic_results_is_an_empty_list() -> None:
    search, _ = adapter(lambda r: httpx.Response(200, json={"knowledgeGraph": {}}))

    assert search.search("q novel") == []


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: httpx.Response(401, json={"message": "Unauthorized"}),
        lambda r: httpx.Response(500),
        lambda r: httpx.Response(200, content=b"not json"),
        lambda r: httpx.Response(200, json=["list"]),
        lambda r: httpx.Response(200, json={"organic": "oops"}),
    ],
)
def test_provider_failures_raise_search_error(handler) -> None:
    search, _ = adapter(handler)

    with pytest.raises(SearchError):
        search.search("q novel")


def test_network_errors_raise_search_error_without_leaking_the_key() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    search, _ = adapter(boom)

    with pytest.raises(SearchError) as info:
        search.search("q novel")
    assert "secret-key" not in str(info.value)
