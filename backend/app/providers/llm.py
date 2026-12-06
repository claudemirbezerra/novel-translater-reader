"""Model adapter for any OpenAI-compatible chat-completions endpoint.

The configured endpoint (``LLM_BASE_URL``) and model (``LLM_MODEL``) decide
which model answers. Prompts and screens never depend on that choice.
"""

import httpx

from app.providers.ports import LlmError


class ChatCompletionsLlm:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        client: httpx.Client | None = None,
        timeout: float = 60.0,
        temperature: float = 0.0,
    ) -> None:
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._model = model
        self._temperature = temperature
        self._client = client or httpx.Client(timeout=timeout)

    def complete(self, *, system: str, user: str) -> str:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self._temperature,
        }
        try:
            response = self._client.post(
                self._url,
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
        except httpx.HTTPError as exc:
            raise LlmError(f"model request failed: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise LlmError(f"model provider answered {response.status_code}")
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LlmError("model provider answered with an unexpected shape") from exc
        if not isinstance(content, str) or not content.strip():
            raise LlmError("model provider answered with no text")
        return content
