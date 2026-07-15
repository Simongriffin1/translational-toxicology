"""OpenAI-compatible HTTP LLM provider — fail-closed, no mock fallback."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Sequence
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from hss_scientific.llm.errors import (
    CancelledLLMError,
    CredentialsMissingError,
    MalformedProviderResponseError,
    PermanentLLMError,
    RetryableLLMError,
    SilentFallbackForbiddenError,
    StructuredOutputError,
    TimeoutLLMError,
)
from hss_scientific.llm.provider import LLMProvider
from hss_scientific.llm.types import (
    ChatMessage,
    ModelMetadata,
    StructuredGenerationResult,
    TokenUsage,
    utc_now_iso,
)

T = TypeVar("T", bound=BaseModel)

PROVIDER_VERSION = "openai-compatible-http-1.0.0"


class OpenAICompatibleLLMProvider(LLMProvider):
    """Production adapter using OpenAI-compatible chat completions + JSON schema."""

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str = "https://api.openai.com/v1",
        model_name: str = "gpt-4o-mini",
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        http_client: Any | None = None,
    ) -> None:
        if not api_key:
            raise CredentialsMissingError(
                "LLM_API_KEY / OPENAI_API_KEY is required for live LLM mode "
                "(fail-closed; mock data will not be substituted)"
            )
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._http_client = http_client  # injectable for tests

    def active_mode(self) -> str:
        return "live"

    def model_metadata(self) -> ModelMetadata:
        return ModelMetadata(
            provider_name="OpenAICompatibleLLMProvider",
            model_name=self._model_name,
            provider_version=PROVIDER_VERSION,
            mode_label="live",
        )

    def structured_generate(
        self,
        schema: type[T],
        messages: Sequence[ChatMessage],
        *,
        prompt_version: str,
        request_id: str | None = None,
        timeout_seconds: float | None = None,
        cancel_event: threading.Event | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
        agent_name: str | None = None,
    ) -> StructuredGenerationResult[T]:
        rid = request_id or str(uuid.uuid4())
        limit = self._timeout_seconds if timeout_seconds is None else timeout_seconds
        started = time.perf_counter()

        if cancel_event is not None and cancel_event.is_set():
            raise CancelledLLMError("generation cancelled before start")

        schema_name = schema.__name__
        json_schema = schema.model_json_schema()
        body: dict[str, Any] = {
            "model": self._model_name,
            "temperature": temperature,
            "messages": [m.to_dict() for m in messages],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": json_schema,
                },
            },
        }
        if seed is not None:
            body["seed"] = seed
        if agent_name:
            body["user"] = f"hss:{agent_name}:{prompt_version}"

        raw = self._request_with_retries(body, timeout=limit, cancel_event=cancel_event, request_id=rid)
        content = _extract_message_content(raw)
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise MalformedProviderResponseError(
                f"provider returned non-JSON content: {exc}"
            ) from exc

        try:
            data = schema.model_validate(payload)
        except ValidationError as exc:
            raise StructuredOutputError(
                f"provider JSON failed schema validation for {schema_name}: {exc}"
            ) from exc

        usage = raw.get("usage") if isinstance(raw, dict) else None
        token_usage = TokenUsage(
            prompt_tokens=int((usage or {}).get("prompt_tokens", 0)),
            completion_tokens=int((usage or {}).get("completion_tokens", 0)),
            total_tokens=int((usage or {}).get("total_tokens", 0)),
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return StructuredGenerationResult(
            data=data,
            request_id=rid,
            prompt_version=prompt_version,
            model=self.model_metadata(),
            token_usage=token_usage,
            latency_ms=elapsed_ms,
            timestamp_utc=utc_now_iso(),
            seed=seed,
            warning=None,
            raw_response_redacted={
                "id": raw.get("id") if isinstance(raw, dict) else None,
                "model": raw.get("model") if isinstance(raw, dict) else None,
                "agent": agent_name,
                "prompt_version": prompt_version,
            },
        )

    def _request_with_retries(
        self,
        body: dict[str, Any],
        *,
        timeout: float,
        cancel_event: threading.Event | None,
        request_id: str,
    ) -> dict[str, Any]:
        attempts = self._max_retries + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            if cancel_event is not None and cancel_event.is_set():
                raise CancelledLLMError("generation cancelled")
            try:
                return self._post_chat(body, timeout=timeout, request_id=request_id)
            except RetryableLLMError as exc:
                last_error = exc
                if attempt + 1 >= attempts:
                    break
                time.sleep(min(2**attempt, 4))
            except TimeoutLLMError:
                raise
            except PermanentLLMError:
                raise
        assert last_error is not None
        raise last_error

    def _post_chat(
        self, body: dict[str, Any], *, timeout: float, request_id: str
    ) -> dict[str, Any]:
        if self._http_client is not None:
            result = self._http_client.post_chat(body, timeout=timeout, request_id=request_id)
            if not isinstance(result, dict):
                raise MalformedProviderResponseError("expected JSON object from HTTP client")
            return result

        url = f"{self._base_url}/chat/completions"
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "X-Request-ID": request_id,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_bytes = resp.read()
        except TimeoutError as exc:
            raise TimeoutLLMError(f"LLM HTTP timeout after {timeout}s") from exc
        except urllib.error.HTTPError as exc:
            # Never fall back to mock.
            if exc.code in {408, 429, 500, 502, 503, 504}:
                raise RetryableLLMError(f"LLM HTTP {exc.code}") from exc
            raise PermanentLLMError(f"LLM HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RetryableLLMError(f"LLM transport error: {exc.reason}") from exc

        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise MalformedProviderResponseError("non-JSON HTTP body") from exc
        if not isinstance(parsed, dict):
            raise MalformedProviderResponseError("expected JSON object from provider")
        return parsed

    def refuse_mock_fallback(self) -> None:
        """Explicit guard used by tests/callers — live path must never swap mocks."""
        raise SilentFallbackForbiddenError(
            "OpenAICompatibleLLMProvider refuses silent mock fallback"
        )


def _extract_message_content(raw: dict[str, Any]) -> str:
    try:
        choices = raw["choices"]
        message = choices[0]["message"]
        content = message["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise MalformedProviderResponseError(
            "provider response missing choices[0].message.content"
        ) from exc
    if not isinstance(content, str) or not content.strip():
        raise MalformedProviderResponseError("provider content empty or non-string")
    return content
