"""Typed shapes for transcriptomic generation (documented Synthesize Bio fields only)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal


class GenerationModeLabel(StrEnum):
    """Evidence/data origin labels — never present mock as live Synthesize output."""

    GENERATED = "GENERATED"
    MOCK = "MOCK"


class RequestKind(StrEnum):
    BASELINE = "baseline"
    REFERENCE_CONDITIONED = "reference_conditioned"
    PREDICT_METADATA = "predict_metadata"


# Documented model IDs from pysynthbio docs (https://docs.synthesize.bio/pysynthbio/).
DOCUMENTATION_KNOWN_MODELS: frozenset[str] = frozenset(
    {
        "gem-1-bulk",
        "gem-1-sc",
        "gem-1-bulk_reference-conditioning",
        "gem-1-sc_reference-conditioning",
        "gem-1-bulk_predict-metadata",
        "gem-1-sc_predict-metadata",
    }
)

BASELINE_MODELS: frozenset[str] = frozenset({"gem-1-bulk", "gem-1-sc"})
REFERENCE_MODELS: frozenset[str] = frozenset(
    {
        "gem-1-bulk_reference-conditioning",
        "gem-1-sc_reference-conditioning",
    }
)
METADATA_MODELS: frozenset[str] = frozenset(
    {
        "gem-1-bulk_predict-metadata",
        "gem-1-sc_predict-metadata",
    }
)

SamplingStrategy = Literal["sample generation", "mean estimation"]


@dataclass(frozen=True, slots=True)
class ModelInfo:
    model_id: str
    display_name: str
    modality: Literal["bulk", "single_cell"]
    family: Literal["baseline", "reference_conditioning", "predict_metadata"]


@dataclass(frozen=True, slots=True)
class ModelCapabilities:
    model_id: str
    family: Literal["baseline", "reference_conditioning", "predict_metadata"]
    modality: Literal["bulk", "single_cell"]
    supported_sampling_strategies: tuple[str, ...]
    supports_seed: bool
    supports_deterministic_latents: bool
    supports_total_count: bool
    supports_fixed_total_count: bool
    supports_conditioning: bool
    requires_reference_counts: bool
    documented_query_fields: tuple[str, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TranscriptomicRequest:
    """Validated generation request preserving documented query fields."""

    model_id: str
    kind: RequestKind
    query: dict[str, Any]
    request_metadata: dict[str, Any] = field(default_factory=dict)
    expected_gene_order: tuple[str, ...] | None = None
    expected_counts_length: int | None = None


@dataclass(frozen=True, slots=True)
class ProviderJobHandle:
    provider_job_id: str
    model_id: str
    status: str


@dataclass(frozen=True, slots=True)
class JobStatusInfo:
    provider_job_id: str
    status: str
    message: str | None = None
    progress: float | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    """Normalized generation output with provenance fields."""

    model_id: str
    package_version: str | None
    request_hash: str
    mode_label: GenerationModeLabel
    evidence_kind: Literal["generated"]
    sampling_strategy: str | None
    seed: int | None
    deterministic_latents: bool | None
    conditioning: list[str] | None
    gene_order: tuple[str, ...]
    metadata: list[dict[str, Any]]
    expression: list[list[float]]
    raw_response: dict[str, Any]
    request_metadata: dict[str, Any]
    warning: str
    latency_ms: int | None = None
