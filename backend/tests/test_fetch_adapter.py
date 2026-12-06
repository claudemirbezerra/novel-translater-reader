"""The page-fetch adapter, against a mocked HTTP transport. No network, no real sleeping."""

import httpx
import pytest

from app.providers.fetch import USER_AGENT, HttpPageFetch
from app.providers.ports import FetchError


class Clock:
    """A fake monotonic clock whose ``sleep`` advances it, and records every pause."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def adapter(handler, *, delay: float = 2.0, **kwargs) -> tuple[HttpPageFetch, list[httpx.Request], Clock]:
    seen: list[httpx.Request] = []
    clock = Clock()

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(recording), follow_redirects=True)
    fetch = HttpPageFetch(
        client=client, delay_seconds=delay, clock=clock.time, sleep=clock.sleep, **kwargs
    )
    return fetch, seen, clock


def html_ok(body: str = "<p>ok</p>", **headers: str) -> httpx.Response:
    return httpx.Response(
        200, content=body.encode("utf-8"), headers={"content-type": "text/html; charset=utf-8", **headers}
    )


def test_gets_one_page_with_the_app_user_agent() -> None:
    fetch, seen, _ = adapter(lambda r: html_ok("<h1>Hi</h1>"))

    page = fetch.fetch("https://novels.test/series/x")

    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].headers["User-Agent"] == USER_AGENT
    assert "Mozilla" not in USER_AGENT
    assert page.url == "https://novels.test/series/x"
    assert page.html == "<h1>Hi</h1>"


def test_returns_the_final_address_after_redirects() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "https://novels.test/new/"})
        return html_ok()

    fetch, _, _ = adapter(handler)

    assert fetch.fetch("https://novels.test/old").url == "https://novels.test/new/"


def test_waits_between_requests_to_the_same_host_but_not_before_the_first() -> None:
    fetch, _, clock = adapter(lambda r: html_ok(), delay=2.0)

    fetch.fetch("https://novels.test/a")
    assert clock.sleeps == []

    fetch.fetch("https://novels.test/b")
    assert clock.sleeps == [2.0]

    clock.now += 5.0  # the reader waited long enough on their own
    fetch.fetch("https://novels.test/c")
    assert clock.sleeps == [2.0]


def test_does_not_wait_between_different_hosts() -> None:
    fetch, _, clock = adapter(lambda r: html_ok(), delay=2.0)

    fetch.fetch("https://one.test/a")
    fetch.fetch("https://two.test/a")

    assert clock.sleeps == []


def test_the_host_is_compared_case_insensitively() -> None:
    fetch, _, clock = adapter(lambda r: html_ok(), delay=2.0)

    fetch.fetch("https://Novels.TEST/a")
    fetch.fetch("https://novels.test/b")

    assert clock.sleeps == [2.0]


@pytest.mark.parametrize("status", [403, 404, 410, 429, 500, 503])
def test_an_error_status_is_a_fetch_error(status: int) -> None:
    fetch, _, _ = adapter(lambda r: httpx.Response(status, text="no"))

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")


def test_a_network_failure_is_a_fetch_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    fetch, _, _ = adapter(handler)

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")


def test_a_redirect_loop_is_a_fetch_error() -> None:
    fetch, _, _ = adapter(lambda r: httpx.Response(302, headers={"location": str(r.url)}))

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")


@pytest.mark.parametrize("url", ["ftp://novels.test/a", "file:///etc/passwd", "novels.test/a", ""])
def test_only_http_and_https_are_fetched(url: str) -> None:
    fetch, seen, _ = adapter(lambda r: html_ok())

    with pytest.raises(FetchError):
        fetch.fetch(url)

    assert seen == []


def test_a_non_page_content_type_is_a_fetch_error() -> None:
    fetch, _, _ = adapter(
        lambda r: httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"})
    )

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")


def test_a_body_over_the_size_limit_is_a_fetch_error() -> None:
    fetch, _, _ = adapter(lambda r: html_ok("x" * 5000), max_bytes=1000)

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")


def test_decodes_with_the_charset_of_the_header() -> None:
    body = "<p>ロディア</p>".encode("shift_jis")
    fetch, _, _ = adapter(
        lambda r: httpx.Response(200, content=body, headers={"content-type": "text/html; charset=Shift_JIS"})
    )

    assert fetch.fetch("https://novels.test/a").html == "<p>ロディア</p>"


def test_decodes_with_the_meta_charset_when_the_header_has_none() -> None:
    body = '<meta charset="shift_jis"><p>ロディア</p>'.encode("shift_jis")
    fetch, _, _ = adapter(
        lambda r: httpx.Response(200, content=body, headers={"content-type": "text/html"})
    )

    assert "ロディア" in fetch.fetch("https://novels.test/a").html


def test_an_unknown_charset_falls_back_to_utf8() -> None:
    body = "<p>olá</p>".encode("utf-8")
    fetch, _, _ = adapter(
        lambda r: httpx.Response(200, content=body, headers={"content-type": "text/html; charset=nope-9"})
    )

    assert fetch.fetch("https://novels.test/a").html == "<p>olá</p>"
