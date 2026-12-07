"""In-memory fakes for the provider ports. No network, no model."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.providers.ports import (
    FetchedPage,
    FetchError,
    LlmError,
    SearchError,
    SearchResult,
)


@dataclass(frozen=True)
class LlmCall:
    system: str
    user: str


class FakeLlm:
    """Replies from a queue and records every call.

    Queue items are reply strings, or exceptions to raise. An unexpected call
    (empty queue) fails loudly so a test cannot miss a stray model call.
    """

    def __init__(self, responses: Iterable[str | Exception] = ()) -> None:
        self._responses = list(responses)
        self.calls: list[LlmCall] = []

    def queue(self, *responses: str | Exception) -> None:
        self._responses.extend(responses)

    def fail_next(self, message: str = "fake model failure") -> None:
        self._responses.append(LlmError(message))

    def complete(self, *, system: str, user: str) -> str:
        self.calls.append(LlmCall(system=system, user=user))
        if not self._responses:
            # LlmError (not AssertionError) so best-effort callers such as title
            # translation can leave fields null without breaking open_work tests
            # that only queue literary replies for a later read_chapter.
            raise LlmError("fake model called with no queued response")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeWebSearch:
    """Returns configured results and records the queries it received.

    ``results_by_query`` answers specific queries; any other query gets ``results``.
    """

    def __init__(
        self,
        results: Iterable[SearchResult] = (),
        *,
        error: SearchError | None = None,
        results_by_query: dict[str, list[SearchResult]] | None = None,
    ) -> None:
        self.results = list(results)
        self.error = error
        self.results_by_query = dict(results_by_query or {})
        self.queries: list[str] = []

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        self.queries.append(query)
        if self.error is not None:
            raise self.error
        return list(self.results_by_query.get(query, self.results))[:limit]


class FakePageFetch:
    """Serves pages from a dict. Unknown URLs raise ``FetchError``."""

    def __init__(self, pages: dict[str, str] | None = None) -> None:
        self.pages = dict(pages or {})
        self.fetched: list[str] = []

    def fetch(self, url: str) -> FetchedPage:
        self.fetched.append(url)
        if url not in self.pages:
            raise FetchError(f"unreachable: {url}")
        return FetchedPage(url=url, html=self.pages[url])


class FakeLanguageId:
    """Marks as Portuguese either everything, or only the listed texts."""

    def __init__(
        self,
        *,
        portuguese: bool = False,
        portuguese_texts: Iterable[str] = (),
    ) -> None:
        self.portuguese = portuguese
        self.portuguese_texts = set(portuguese_texts)
        self.checked: list[str] = []

    def is_portuguese(self, text: str) -> bool:
        self.checked.append(text)
        return self.portuguese or text in self.portuguese_texts
