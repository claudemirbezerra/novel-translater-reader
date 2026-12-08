"""Model adapter for any OpenAI-compatible chat-completions endpoint.

The configured endpoint (``LLM_BASE_URL``) and model (``LLM_MODEL``) decide
which model answers. Prompts and screens never depend on that choice.

Transient HTTP 429 / 5xx answers are retried up to 3 attempts with short
waits (0.5s then 1.0s). Other 4xx and transport errors fail immediately.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from app.providers.ports import LlmError

_MAX_ATTEMPTS = 3
_RETRY_WAITS = (0.5, 1.0)


def _retryable(status_code: int) -> bool:
    return status_code == 429 or 500 <= status_code <= 599


class ChatCompletionsLlm:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        client: httpx.Client | None = None,
        timeout: float = 300.0,
        temperature: float = 0.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._model = model
        self._temperature = temperature
        # Connect fails fast; read waits for the full non-streaming completion.
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(timeout, connect=10.0)
        )
        self._sleep = sleep

    def complete(self, *, system: str, user: str) -> str:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self._temperature,
            # Soft local models often wrap JSON in prose; ask the endpoint for JSON.
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        last_status: int | None = None

        for attempt in range(_MAX_ATTEMPTS):
            try:
                response = self._client.post(self._url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                raise LlmError(f"model request failed: {type(exc).__name__}") from exc

            if response.status_code == 200:
                return self._content(response)

            last_status = response.status_code
            if not _retryable(response.status_code) or attempt >= _MAX_ATTEMPTS - 1:
                raise LlmError(f"model provider answered {response.status_code}")

            self._sleep(_RETRY_WAITS[attempt])

        raise LlmError(f"model provider answered {last_status}")

    def _content(self, response: httpx.Response) -> str:
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LlmError("model provider answered with an unexpected shape") from exc
        if not isinstance(content, str) or not content.strip():
            raise LlmError("model provider answered with no text")
        return content
