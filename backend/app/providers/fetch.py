"""Page-fetch adapter: one GET per call, with the app's own User-Agent.

Requests to the same host are spaced by ``delay_seconds`` (constitution, IV).
Only http and https are fetched; the body is size-capped and decoded with the
charset of the response (header, then ``<meta>``, then UTF-8).

The address comes from the reader, so it is not trusted: every destination,
including each redirect hop (followed here, not by the HTTP client), must
resolve only to public addresses. Loopback, private, link-local (cloud metadata
included), carrier-grade NAT and other reserved ranges are refused before any
request is sent. The name is resolved once to check it and again by the HTTP
client to connect, so a DNS answer that changes in between (rebinding) is not
covered; that needs a pinned-address transport if the app is ever exposed.
"""

import codecs
import ipaddress
import re
import socket
import threading
import time
from collections.abc import Callable
from urllib.parse import urljoin, urlsplit

import httpx

from app.providers.ports import FetchedPage, FetchError

USER_AGENT = "NovelTranslaterReader/0.1 (personal reader; one page per request)"

DEFAULT_DELAY_SECONDS = 1.5
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 20.0
MAX_REDIRECTS = 5
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})

_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-:.]+)""", re.IGNORECASE)
_TEXT_TYPES = ("text/", "application/xhtml", "application/xml")


def system_resolver(host: str) -> list[str]:
    """Every address the system resolver gives for ``host``."""
    infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


def _is_public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global


def _charset_from_header(content_type: str) -> str | None:
    match = re.search(r"charset\s*=\s*[\"']?([^\s;\"']+)", content_type, re.IGNORECASE)
    return match.group(1) if match else None


def _known(charset: str | None) -> str | None:
    if not charset:
        return None
    try:
        return codecs.lookup(charset).name
    except LookupError:
        return None


def _decode(body: bytes, content_type: str) -> str:
    charset = _known(_charset_from_header(content_type))
    if charset is None:
        meta = _META_CHARSET.search(body[:4096])
        charset = _known(meta.group(1).decode("ascii", "ignore") if meta else None)
    return body.decode(charset or "utf-8", errors="replace")


class HttpPageFetch:
    def __init__(
        self,
        *,
        client: httpx.Client | None = None,
        delay_seconds: float = DEFAULT_DELAY_SECONDS,
        max_bytes: int = DEFAULT_MAX_BYTES,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        resolver: Callable[[str], list[str]] = system_resolver,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client or httpx.Client(timeout=timeout)
        self._delay = delay_seconds
        self._max_bytes = max_bytes
        self._resolver = resolver
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._next_slot: dict[str, float] = {}

    def _wait_turn(self, host: str) -> None:
        """Reserve the next slot for the host, then sleep outside the lock until it."""
        with self._lock:
            now = self._clock()
            slot = max(now, self._next_slot.get(host, now))
            self._next_slot[host] = slot + self._delay
        if slot > now:
            self._sleep(slot - now)

    def _check_destination(self, url: str) -> str:
        """The lower-case host of ``url``, or ``FetchError`` if it may not be requested."""
        try:
            parts = urlsplit(url)
            host = parts.hostname
        except ValueError as exc:
            raise FetchError("the address is not valid") from exc
        if parts.scheme not in ("http", "https") or not host:
            raise FetchError("only http and https pages can be fetched")
        try:
            addresses = self._resolver(host)
        except OSError as exc:
            raise FetchError("the host could not be resolved") from exc
        if not addresses or not all(_is_public(a) for a in addresses):
            raise FetchError("the host is not a public address")
        return host.lower()

    def fetch(self, url: str) -> FetchedPage:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            host = self._check_destination(current)
            self._wait_turn(host)
            try:
                with self._client.stream(
                    "GET",
                    current,
                    headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
                    follow_redirects=False,
                ) as response:
                    if response.status_code in _REDIRECT_STATUSES:
                        location = response.headers.get("location")
                        if not location:
                            raise FetchError("the page redirected nowhere")
                        try:
                            current = urljoin(current, location)
                        except ValueError as exc:
                            raise FetchError("the page redirected to an invalid address") from exc
                        continue  # the next hop is checked like the first request
                    if response.status_code != 200:
                        raise FetchError(f"the page answered {response.status_code}")
                    content_type = response.headers.get("content-type", "")
                    if content_type and not content_type.lower().startswith(_TEXT_TYPES):
                        raise FetchError("the address is not a web page")
                    body = bytearray()
                    for piece in response.iter_bytes():
                        body.extend(piece)
                        if len(body) > self._max_bytes:
                            raise FetchError("the page is too large")
            except httpx.HTTPError as exc:
                raise FetchError(f"the page request failed: {type(exc).__name__}") from exc
            return FetchedPage(url=current, html=_decode(bytes(body), content_type))
        raise FetchError("the page redirected too many times")
