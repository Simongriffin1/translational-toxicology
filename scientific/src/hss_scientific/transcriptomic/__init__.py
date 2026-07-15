"""Transcriptomic generation providers (Synthesize Bio + mock)."""

from hss_scientific.transcriptomic.errors import (
    PermanentProviderError,
    ProviderError,
    RetryableProviderError,
    UnsupportedRequestError,
    ValidationProviderError,
)
from hss_scientific.transcriptomic.factory import (
    TranscriptomicMode,
    create_transcriptomic_provider,
    resolve_api_key,
)
from hss_scientific.transcriptomic.mock import MockTranscriptomicGenerationProvider
from hss_scientific.transcriptomic.provider import TranscriptomicGenerationProvider
from hss_scientific.transcriptomic.synthesize import SynthesizeBioProvider
from hss_scientific.transcriptomic.types import (
    DOCUMENTATION_KNOWN_MODELS,
    GenerationModeLabel,
    GenerationResult,
    JobStatusInfo,
    ModelCapabilities,
    ModelInfo,
    ProviderJobHandle,
    RequestKind,
    TranscriptomicRequest,
)

__all__ = [
    "DOCUMENTATION_KNOWN_MODELS",
    "GenerationModeLabel",
    "GenerationResult",
    "JobStatusInfo",
    "MockTranscriptomicGenerationProvider",
    "ModelCapabilities",
    "ModelInfo",
    "PermanentProviderError",
    "ProviderError",
    "ProviderJobHandle",
    "RequestKind",
    "RetryableProviderError",
    "SynthesizeBioProvider",
    "TranscriptomicGenerationProvider",
    "TranscriptomicMode",
    "TranscriptomicRequest",
    "UnsupportedRequestError",
    "ValidationProviderError",
    "create_transcriptomic_provider",
    "resolve_api_key",
]
