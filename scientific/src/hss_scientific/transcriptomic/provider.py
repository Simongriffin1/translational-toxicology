"""TranscriptomicGenerationProvider port."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from hss_scientific.transcriptomic.types import (
    GenerationResult,
    JobStatusInfo,
    ModelCapabilities,
    ModelInfo,
    ProviderJobHandle,
    TranscriptomicRequest,
)


class TranscriptomicGenerationProvider(ABC):
    """Typed adapter for transcriptomic generation backends."""

    @abstractmethod
    def active_mode(self) -> str:
        """Return active mode label: disabled | mock | live."""

    @abstractmethod
    def list_models(self) -> list[ModelInfo]:
        """List models available from this provider."""

    @abstractmethod
    def get_model_capabilities(self, model_id: str) -> ModelCapabilities:
        """Return documented capabilities for a model."""

    @abstractmethod
    def get_example_query(self, model_id: str) -> dict[str, Any]:
        """Return an example query structure for the model."""

    @abstractmethod
    def validate_request(self, request: TranscriptomicRequest) -> None:
        """Validate request against capabilities; raise on failure."""

    @abstractmethod
    def generate_baseline(self, request: TranscriptomicRequest) -> GenerationResult:
        """Generate baseline expression from metadata."""

    @abstractmethod
    def generate_reference_conditioned(self, request: TranscriptomicRequest) -> GenerationResult:
        """Generate expression conditioned on a reference counts vector."""

    @abstractmethod
    def predict_metadata(self, request: TranscriptomicRequest) -> GenerationResult:
        """Predict metadata from expression counts."""

    @abstractmethod
    def get_job_status(self, provider_job_id: str) -> JobStatusInfo:
        """Return status for a provider-tracked job (local handle when SDK is sync)."""

    @abstractmethod
    def fetch_result(self, provider_job_id: str) -> GenerationResult:
        """Fetch a completed result for a provider job handle."""

    def submit_async(self, request: TranscriptomicRequest) -> ProviderJobHandle:
        """Optional async submit; default implementations may raise."""
        raise NotImplementedError("async submit is handled by the application job queue")
