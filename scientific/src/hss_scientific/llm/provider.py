"""LLMProvider port — structured generation only (no unrestricted chat)."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TypeVar

from pydantic import BaseModel

from hss_scientific.llm.types import ChatMessage, ModelMetadata, StructuredGenerationResult

T = TypeVar("T", bound=BaseModel)


class LLMProvider(ABC):
    """Provider-independent adapter for scientific copilot agents."""

    @abstractmethod
    def active_mode(self) -> str:
        """Return active mode label: disabled | mock | live."""

    @abstractmethod
    def model_metadata(self) -> ModelMetadata:
        """Return provider/model/version metadata for provenance."""

    @abstractmethod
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
        """Generate a typed object matching ``schema``.

        Implementations must validate against the schema, record token usage,
        support timeout/cancellation, and never silently fall back to mock data
        when operating in live mode.
        """
