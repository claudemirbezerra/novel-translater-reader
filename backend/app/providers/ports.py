"""Ports for everything the backend reaches outside the process.

The domain depends only on these interfaces, so swapping the model, the
search provider, or the page fetcher never touches prompts or screens.
Implementations raise the matching ``ProviderError`` subclass on failure.
"""

from dataclasses import dataclass
from typing import Protocol


class ProviderError(Exception):
    """Base class for a failure in an external provider."""


class LlmError(ProviderError):
    """The model call failed or returned nothing usable."""


class SearchError(ProviderError):
    """The web search failed."""


class FetchError(ProviderError):
    """The page could not be downloaded."""


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str | None = None


@dataclass(frozen=True)
class FetchedPage:
    url: str  # final URL, after redirects
    html: str


class Llm(Protocol):
    def complete(self, *, system: str, user: str) -> str:
        """Send a system prompt and one user message; return the model text."""
        ...


class WebSearch(Protocol):
    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        """Organic results only, in the provider's rank order, at most ``limit``.

        Paid ads are never returned. Result pages are not opened.
        """
        ...


class PageFetch(Protocol):
    def fetch(self, url: str) -> FetchedPage:
        """Download exactly one page."""
        ...


class LanguageId(Protocol):
    def is_portuguese(self, text: str) -> bool:
        """True when the text is already Portuguese."""
        ...
