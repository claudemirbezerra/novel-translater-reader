"""The chat-completions adapter, against a mocked HTTP transport. No network."""

import json

import httpx
import pytest

from app.providers.llm import ChatCompletionsLlm
from app.providers.ports import LlmError

BASE = "https://generativelanguage.googleapis.com/v1beta/openai/"


def adapter(
    handler,
    base_url: str = BASE,
    *,
    sleep=None,
) -> tuple[ChatCompletionsLlm, list[httpx.Request], list[float]]:
    seen: list[httpx.Request] = []
    sleeps: list[float] = []

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    def record_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if sleep is not None:
            sleep(seconds)

    client = httpx.Client(transport=httpx.MockTransport(recording))
    llm = ChatCompletionsLlm(
        base_url=base_url,
        api_key="secret-key",
        model="m-1",
        client=client,
        sleep=record_sleep,
    )
    return llm, seen, sleeps


def ok(content) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_posts_system_and_user_messages_to_chat_completions() -> None:
    llm, seen, _ = adapter(lambda r: ok("resposta"))

    assert llm.complete(system="SYS", user="USR") == "resposta"

    request = seen[0]
    assert request.method == "POST"
    assert str(request.url) == BASE + "chat/completions"
    assert request.headers["Authorization"] == "Bearer secret-key"
    assert json.loads(request.read()) == {
        "model": "m-1",
        "messages": [
            {"role": "system", "content": "SYS"},
            {"role": "user", "content": "USR"},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }


@pytest.mark.parametrize("base", ["https://x.test/v1", "https://x.test/v1/"])
def test_base_url_slash_does_not_matter(base: str) -> None:
    llm, seen, _ = adapter(lambda r: ok("x"), base_url=base)

    llm.complete(system="s", user="u")

    assert str(seen[0].url) == "https://x.test/v1/chat/completions"


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: httpx.Response(429, json={"error": "rate"}),
        lambda r: httpx.Response(500),
        lambda r: httpx.Response(200, content=b"not json"),
        lambda r: httpx.Response(200, json={"choices": []}),
        lambda r: httpx.Response(200, json={"nothing": 1}),
        lambda r: ok(None),
        lambda r: ok("   "),
        lambda r: ok(["not", "a", "string"]),
    ],
)
def test_failures_and_empty_answers_raise_llm_error(handler) -> None:
    llm, _, _ = adapter(handler)

    with pytest.raises(LlmError):
        llm.complete(system="s", user="u")


def test_retries_429_then_succeeds_without_real_sleep() -> None:
    statuses = iter([429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        code = next(statuses)
        if code == 200:
            return ok("depois do retry")
        return httpx.Response(429, json={"error": "rate"})

    llm, seen, sleeps = adapter(handler)

    assert llm.complete(system="s", user="u") == "depois do retry"
    assert len(seen) > 1
    assert sleeps == [0.5]


def test_three_503s_raise_llm_error_after_retries() -> None:
    llm, seen, sleeps = adapter(lambda r: httpx.Response(503))

    with pytest.raises(LlmError) as info:
        llm.complete(system="s", user="u")

    assert "503" in str(info.value)
    assert "secret-key" not in str(info.value)
    assert len(seen) == 3
    assert sleeps == [0.5, 1.0]


@pytest.mark.parametrize("status", [400, 401])
def test_client_errors_fail_on_first_request(status: int) -> None:
    llm, seen, sleeps = adapter(lambda r: httpx.Response(status))

    with pytest.raises(LlmError) as info:
        llm.complete(system="s", user="u")

    assert str(status) in str(info.value)
    assert len(seen) == 1
    assert sleeps == []


def test_network_errors_raise_llm_error_without_leaking_the_key() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    llm, seen, sleeps = adapter(boom)

    with pytest.raises(LlmError) as info:
        llm.complete(system="s", user="u")
    assert "secret-key" not in str(info.value)
    assert len(seen) == 1
    assert sleeps == []
