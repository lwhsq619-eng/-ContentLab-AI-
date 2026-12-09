import json
from typing import Any, Callable

import httpx

from app.providers.errors import ProviderError


PostCallable = Callable[..., Any]


class ChatCompletionsClient:
    """Minimal OpenAI-compatible chat client used by vendor adapters.

    The API key is never logged. Transport faults and HTTP status codes are
    translated into ProviderError so the workflow can retry or refund.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout_seconds: float = 120.0,
        post: PostCallable | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._post = post or httpx.post

    def chat(
        self,
        provider_name: str,
        model: str,
        messages: list[dict],
        *,
        json_mode: bool = False,
        max_tokens: int = 4000,
        temperature: float = 0.4,
    ) -> str:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            response = self._post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise ProviderError(provider_name, "Provider request timed out.") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(provider_name, "Provider request failed.") from exc

        status_code = int(getattr(response, "status_code", 0))
        if status_code >= 400:
            raise ProviderError(
                provider_name,
                f"Provider returned HTTP {status_code}.",
                retryable=status_code == 429 or status_code >= 500,
            )
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                provider_name,
                "Provider returned an unexpected response.",
                retryable=False,
            ) from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError(provider_name, "Provider returned an empty response.")
        return content


def extract_json_object(text: str, provider_name: str) -> dict:
    """Parse a JSON object from model output, tolerating code fences."""
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = candidate.split("\n", 1)[-1] if "\n" in candidate else candidate
        if candidate.endswith("```"):
            candidate = candidate[:-3]
        candidate = candidate.strip()
    for attempt in (candidate, None):
        try:
            parsed = json.loads(attempt if attempt is not None else text)
        except (ValueError, TypeError):
            continue
        if isinstance(parsed, dict):
            return parsed
        raise ProviderError(provider_name, "Model output was not a JSON object.", retryable=False)
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
        except ValueError as exc:
            raise ProviderError(
                provider_name, "Model output was not valid JSON.", retryable=False
            ) from exc
        if isinstance(parsed, dict):
            return parsed
    raise ProviderError(provider_name, "Model output was not valid JSON.", retryable=False)
