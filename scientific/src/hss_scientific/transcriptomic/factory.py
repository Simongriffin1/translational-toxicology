"""Feature-flagged factory for transcriptomic generation providers."""

from __future__ import annotations

import os
from enum import StrEnum
from typing import Any, Literal

from hss_scientific.transcriptomic.errors import CredentialsMissingError, PermanentProviderError
from hss_scientific.transcriptomic.mock import MockTranscriptomicGenerationProvider
from hss_scientific.transcriptomic.provider import TranscriptomicGenerationProvider
from hss_scientific.transcriptomic.synthesize import SynthesizeBioProvider
from hss_scientific.transcriptomic.types import (
    GenerationResult,
    JobStatusInfo,
    ModelCapabilities,
    ModelInfo,
    TranscriptomicRequest,
)


class TranscriptomicMode(StrEnum):
    DISABLED = "disabled"
    MOCK = "mock"
    LIVE = "live"


def resolve_api_key(
    *,
    synthesize_api_key: str | None = None,
    synthbio_api_key: str | None = None,
) -> str | None:
    """Official env name is SYNTHESIZE_API_KEY; SYNTHBIO_API_KEY is an optional alias."""
    if synthesize_api_key:
        return synthesize_api_key
    if synthbio_api_key:
        return synthbio_api_key
    official = os.environ.get("SYNTHESIZE_API_KEY")
    if official:
        return official
    return os.environ.get("SYNTHBIO_API_KEY")


def create_transcriptomic_provider(
    *,
    enabled: bool,
    mode: Literal["disabled", "mock", "live"] | TranscriptomicMode,
    api_key: str | None = None,
    timeout_seconds: int = 900,
    max_retries: int = 2,
    mock_delay_seconds: float = 0.0,
    mock_fail_times: int = 0,
    sdk: object | None = None,
) -> TranscriptomicGenerationProvider:
    """Create provider according to feature flags.

    - Integration disabled by default.
    - Mock mode must be explicit.
    - Live mode fails closed without credentials (never silent mock fallback).
    """
    resolved_mode = TranscriptomicMode(mode)
    if not enabled or resolved_mode == TranscriptomicMode.DISABLED:
        return DisabledTranscriptomicGenerationProvider()

    if resolved_mode == TranscriptomicMode.MOCK:
        return MockTranscriptomicGenerationProvider(
            delay_seconds=mock_delay_seconds,
            fail_times=mock_fail_times,
        )

    if resolved_mode == TranscriptomicMode.LIVE:
        key = api_key or resolve_api_key()
        if not key:
            raise CredentialsMissingError(
                "Live transcriptomic generation requested but SYNTHESIZE_API_KEY is absent "
                "(fail-closed; mock data will not be substituted)"
            )
        return SynthesizeBioProvider(
            api_key=key,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            sdk=sdk,
        )

    raise PermanentProviderError(f"unknown transcriptomic generation mode: {mode}")


class DisabledTranscriptomicGenerationProvider(TranscriptomicGenerationProvider):
    """Fail-closed placeholder when integration is disabled."""

    def active_mode(self) -> str:
        return "disabled"

    def list_models(self) -> list[ModelInfo]:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def get_model_capabilities(self, model_id: str) -> ModelCapabilities:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def get_example_query(self, model_id: str) -> dict[str, Any]:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def validate_request(self, request: TranscriptomicRequest) -> None:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def generate_baseline(self, request: TranscriptomicRequest) -> GenerationResult:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def generate_reference_conditioned(self, request: TranscriptomicRequest) -> GenerationResult:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def predict_metadata(self, request: TranscriptomicRequest) -> GenerationResult:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def get_job_status(self, provider_job_id: str) -> JobStatusInfo:
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    def fetch_result(self, provider_job_id: str) -> GenerationResult:
        raise PermanentProviderError("transcriptomic generation integration is disabled")
