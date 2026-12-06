"""The page-fetch adapter, against a mocked HTTP transport. No network, no real sleeping."""

import ipaddress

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


PUBLIC_IP = "93.184.216.34"


def public(host: str) -> list[str]:
    """A resolver with no network: every host is on a public address."""
    return [PUBLIC_IP]


def like_dns(host: str) -> list[str]:
    """``localhost`` is loopback, a literal address is itself, any other name is public."""
    bare = host.strip("[]")
    if bare == "localhost":
        return ["127.0.0.1"]
    try:
        ipaddress.ip_address(bare)
    except ValueError:
        return [PUBLIC_IP]
    return [bare]


def adapter(
    handler, *, delay: float = 2.0, resolver=public, **kwargs
) -> tuple[HttpPageFetch, list[httpx.Request], Clock]:
    seen: list[httpx.Request] = []
    clock = Clock()

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(recording), follow_redirects=True)
    fetch = HttpPageFetch(
        client=client,
        delay_seconds=delay,
        clock=clock.time,
        sleep=clock.sleep,
        resolver=resolver,
        **kwargs,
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


# ------------------------------------------------- destinations and redirects


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://127.1.2.3:8000/x",
        "http://localhost/",
        "http://10.0.0.5/",
        "http://172.16.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1/",
        "http://0.0.0.0/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fe80::1]/",
        "http://[fd00::1]/",
    ],
)
def test_a_non_public_destination_is_never_requested(url: str) -> None:
    fetch, seen, _ = adapter(lambda r: html_ok(), resolver=like_dns)

    with pytest.raises(FetchError):
        fetch.fetch(url)

    assert seen == []


def test_a_host_that_resolves_to_a_private_address_is_blocked() -> None:
    fetch, seen, _ = adapter(lambda r: html_ok(), resolver=lambda host: ["10.1.2.3"])

    with pytest.raises(FetchError):
        fetch.fetch("https://internal.novels.test/a")

    assert seen == []


def test_every_address_of_a_host_must_be_public() -> None:
    fetch, seen, _ = adapter(
        lambda r: html_ok(), resolver=lambda host: [PUBLIC_IP, "192.168.0.9"]
    )

    with pytest.raises(FetchError):
        fetch.fetch("https://mixed.novels.test/a")

    assert seen == []


def test_a_host_that_does_not_resolve_is_a_fetch_error() -> None:
    def resolver(host: str) -> list[str]:
        raise OSError("name not known")

    fetch, seen, _ = adapter(lambda r: html_ok(), resolver=resolver)

    with pytest.raises(FetchError):
        fetch.fetch("https://nowhere.test/a")

    assert seen == []


def test_a_public_literal_address_is_allowed() -> None:
    fetch, seen, _ = adapter(lambda r: html_ok(), resolver=lambda host: [host])

    assert fetch.fetch("http://93.184.216.34/a").html == "<p>ok</p>"
    assert len(seen) == 1


@pytest.mark.parametrize(
    "location",
    [
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost:8000/api/works",
        "http://[::1]/",
        "ftp://novels.test/file",
        "file:///etc/passwd",
    ],
)
def test_a_redirect_to_a_blocked_destination_is_not_followed(location: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": location})

    fetch, seen, _ = adapter(handler, resolver=like_dns)

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")

    assert [str(r.url) for r in seen] == ["https://novels.test/a"]  # the second hop is never sent


def test_a_redirect_to_a_host_that_resolves_privately_is_not_followed() -> None:
    def resolver(host: str) -> list[str]:
        return ["10.0.0.7"] if host == "sneaky.test" else [PUBLIC_IP]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(301, headers={"location": "https://sneaky.test/in"})

    fetch, seen, _ = adapter(handler, resolver=resolver)

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")

    assert len(seen) == 1


def test_a_chain_of_public_redirects_is_followed_to_the_last_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/a":
            return httpx.Response(301, headers={"location": "/b"})  # relative
        if request.url.path == "/b":
            return httpx.Response(302, headers={"location": "https://other.test/c"})
        return html_ok("<p>end</p>")

    fetch, seen, _ = adapter(handler)

    page = fetch.fetch("https://novels.test/a")

    assert page.url == "https://other.test/c"
    assert page.html == "<p>end</p>"
    assert [str(r.url) for r in seen] == [
        "https://novels.test/a",
        "https://novels.test/b",
        "https://other.test/c",
    ]


def test_too_many_redirects_is_a_fetch_error() -> None:
    counter = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(302, headers={"location": f"/hop{counter['n']}"})

    fetch, seen, _ = adapter(handler)

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")

    assert len(seen) <= 10


def test_a_redirect_without_a_location_is_a_fetch_error() -> None:
    fetch, _, _ = adapter(lambda r: httpx.Response(302))

    with pytest.raises(FetchError):
        fetch.fetch("https://novels.test/a")