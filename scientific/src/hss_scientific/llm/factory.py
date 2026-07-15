"""Feature-flagged factory for LLM providers."""

from __future__ import annotations

import os
import threading
from collections.abc import Sequence
from typing import Literal, TypeVar

from pydantic import BaseModel

from hss_scientific.llm.errors import CredentialsMissingError, LLMDisabledError, PermanentLLMError
from hss_scientific.llm.mock import MockLLMProvider
from hss_scientific.llm.openai_compatible import OpenAICompatibleLLMProvider
from hss_scientific.llm.provider import LLMProvider
from hss_scientific.llm.types import ChatMessage, LLMMode, ModelMetadata, StructuredGenerationResult

T = TypeVar("T", bound=BaseModel)


def resolve_llm_api_key(
    *,
    llm_api_key: str | None = None,
    openai_api_key: str | None = None,
) -> str | None:
    """Official preferred name LLM_API_KEY; OPENAI_API_KEY accepted as alias."""
    if llm_api_key:
        return llm_api_key
    if openai_api_key:
        return openai_api_key
    official = os.environ.get("LLM_API_KEY")
    if official:
        return official
    return os.environ.get("OPENAI_API_KEY")


def create_llm_provider(
    *,
    enabled: bool,
    mode: Literal["disabled", "mock", "live"] | LLMMode,
    api_key: str | None = None,
    base_url: str = "https://api.openai.com/v1",
    model_name: str = "gpt-4o-mini",
    timeout_seconds: float = 60.0,
    max_retries: int = 2,
    mock_seed: int = 0,
    mock_delay_seconds: float = 0.0,
    http_client: object | None = None,
) -> LLMProvider:
    """Create LLM provider according to feature flags.

    - AI disabled by default.
    - Mock mode must be explicit.
    - Live mode fails closed without credentials (never silent mock fallback).
    """
    resolved = LLMMode(mode)
    if not enabled or resolved == LLMMode.DISABLED:
        return DisabledLLMProvider()

    if resolved == LLMMode.MOCK:
        return MockLLMProvider(seed=mock_seed, delay_seconds=mock_delay_seconds)

    if resolved == LLMMode.LIVE:
        key = api_key or resolve_llm_api_key()
        if not key:
            raise CredentialsMissingError(
                "Live LLM mode requested but LLM_API_KEY is absent "
                "(fail-closed; mock data will not be substituted)"
            )
        return OpenAICompatibleLLMProvider(
            api_key=key,
            base_url=base_url,
            model_name=model_name,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
        )

    raise PermanentLLMError(f"unknown LLM mode: {mode}")


class DisabledLLMProvider(LLMProvider):
    """Fail-closed placeholder when AI copilot is disabled."""

    def active_mode(self) -> str:
        return "disabled"

    def model_metadata(self) -> ModelMetadata:
        return ModelMetadata(
            provider_name="DisabledLLMProvider",
            model_name="none",
            provider_version="disabled-1.0.0",
            mode_label="disabled",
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
        raise LLMDisabledError(
            "AI scientific copilot is disabled "
            "(set LLM_ENABLED=true and LLM_MODE=mock|live explicitly)"
        )
