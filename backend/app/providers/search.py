"""Web search adapter for a Serper-style provider (https://google.serper.dev/search).

One POST per search. Only organic results are kept; paid ads and anything that
is not a web link are dropped. The pages behind the results are never opened.
"""

from urllib.parse import urlparse

import httpx

from app.providers.ports import SearchError, SearchResult

_AD_TYPES = {"ad", "ads", "sponsored"}
_AD_FLAGS = ("isAd", "is_ad", "ad", "sponsored")


def _is_ad(item: dict) -> bool:
    if any(item.get(flag) is True for flag in _AD_FLAGS):
        return True
    kind = item.get("type")
    return isinstance(kind, str) and kind.strip().lower() in _AD_TYPES


def _is_web_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


class SerperWebSearch:
    def __init__(
        self,
        *,
        url: str,
        api_key: str,
        client: httpx.Client | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._url = url
        self._api_key = api_key
        self._client = client or httpx.Client(timeout=timeout)

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        try:
            response = self._client.post(
                self._url,
                json={"q": query, "num": limit},
                headers={"X-API-KEY": self._api_key},
            )
        except httpx.HTTPError as exc:
            raise SearchError(f"search request failed: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise SearchError(f"search provider answered {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise SearchError("search provider answered with invalid JSON") from exc
        if not isinstance(data, dict):
            raise SearchError("search provider answered with an unexpected shape")

        organic = data.get("organic", [])
        if not isinstance(organic, list):
            raise SearchError("search provider answered with an unexpected shape")

        results: list[SearchResult] = []
        for item in organic:
            if not isinstance(item, dict) or _is_ad(item):
                continue
            title, link, snippet = item.get("title"), item.get("link"), item.get("snippet")
            if not isinstance(title, str) or not title.strip():
                continue
            if not isinstance(link, str) or not _is_web_url(link):
                continue
            clean_snippet = snippet.strip() if isinstance(snippet, str) else ""
            results.append(
                SearchResult(title=title.strip(), url=link, snippet=clean_snippet or None)
            )
        return results[:limit]
