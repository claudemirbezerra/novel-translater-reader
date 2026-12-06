"""Default providers until a real adapter is wired in.

Each one fails with the matching ``ProviderError`` so the API answers with a
clear JSON error instead of crashing.
"""

from app.providers.ports import (
    FetchedPage,
    FetchError,
    LlmError,
    SearchError,
    SearchResult,
)


class UnconfiguredLlm:
    def complete(self, *, system: str, user: str) -> str:
        raise LlmError("model provider is not configured")


class UnconfiguredWebSearch:
    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        raise SearchError("search provider is not configured")


class UnconfiguredPageFetch:
    def fetch(self, url: str) -> FetchedPage:
        raise FetchError("page fetcher is not configured")


class UnconfiguredLanguageId:
    def is_portuguese(self, text: str) -> bool:
        return False
