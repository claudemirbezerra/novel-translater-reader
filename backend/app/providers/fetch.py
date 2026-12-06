"""Page-fetch adapter: one GET per call, with the app's own User-Agent.

Requests to the same host are spaced by ``delay_seconds`` (constitution, IV).
Only http and https are fetched; the body is size-capped and decoded with the
charset of the response (header, then ``<meta>``, then UTF-8).
"""

import codecs
import re
import threading
import time
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from app.providers.ports import FetchedPage, FetchError

USER_AGENT = "NovelTranslaterReader/0.1 (personal reader; one page per request)"

DEFAULT_DELAY_SECONDS = 1.5
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 20.0
MAX_REDIRECTS = 5

_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-:.]+)""", re.IGNORECASE)
_TEXT_TYPES = ("text/", "application/xhtml", "application/xml")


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
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client or httpx.Client(
            timeout=timeout, follow_redirects=True, max_redirects=MAX_REDIRECTS
        )
        self._delay = delay_seconds
        self._max_bytes = max_bytes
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

    def fetch(self, url: str) -> FetchedPage:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise FetchError("only http and https pages can be fetched")

        self._wait_turn(parts.hostname.lower())
        try:
            with self._client.stream(
                "GET",
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            ) as response:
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
                final_url = str(response.url)
        except httpx.HTTPError as exc:
            raise FetchError(f"the page request failed: {type(exc).__name__}") from exc

        return FetchedPage(url=final_url, html=_decode(bytes(body), content_type))
