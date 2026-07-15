"""Pydantic schemas for transcriptomic simulation APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ModelCapabilitiesRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    family: str
    modality: str
    supported_sampling_strategies: list[str]
    supports_seed: bool
    supports_deterministic_latents: bool
    supports_total_count: bool
    supports_fixed_total_count: bool
    supports_conditioning: bool
    requires_reference_counts: bool
    documented_query_fields: list[str]
    notes: list[str] = Field(default_factory=list)


class ModelInfoRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    display_name: str
    modality: str
    family: str
    capabilities: ModelCapabilitiesRead | None = None


class ModelListResponse(BaseModel):
    items: list[ModelInfoRead]
    active_mode: Literal["disabled", "mock", "live"]
    integration_enabled: bool
    warning: str


class ExampleQueryResponse(BaseModel):
    model_id: str
    example: dict[str, Any]
    active_mode: str


class SimulationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    kind: Literal["baseline", "reference_conditioned", "predict_metadata"]
    query: dict[str, Any]
    request_metadata: dict[str, Any] = Field(default_factory=dict)
    expected_gene_order: list[str] | None = None


class ProviderJobRead(BaseModel):
    id: UUID
    status: str
    attempts: int
    progress: float | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class ArtifactRead(BaseModel):
    id: UUID
    content_hash: str
    storage_key: str
    media_type: str | None = None
    is_raw_provider_response: bool | None = None
    gene_order: list[str] | None = None
    n_samples: int | None = None
    n_genes: int | None = None
    mode_label: str | None = None
    evidence_kind: str | None = None


class ProvenanceRead(BaseModel):
    model_id: str
    package_version: str | None
    request_hash: str
    provider_mode: str
    mode_label: str | None
    evidence_kind: str
    sampling_strategy: str | None = None
    seed: int | None = None
    deterministic_latents: bool | None = None
    conditioning: list[str] | None = None
    warning: str | None = None
    extras: dict[str, Any] = Field(default_factory=dict)


class SimulationRunRead(BaseModel):
    id: UUID
    simulation_request_id: UUID
    project_id: UUID
    organization_id: UUID
    status: str
    provider_mode: str
    model_id: str
    kind: str
    package_version: str | None
    mode_label: str | None
    evidence_kind: str
    warning: str | None
    error_message: str | None
    request_hash: str
    started_at: datetime | None
    finished_at: datetime | None
    latency_ms: int | None
    provenance: ProvenanceRead
    provider_jobs: list[ProviderJobRead] = Field(default_factory=list)
    expression_artifacts: list[ArtifactRead] = Field(default_factory=list)
    input_artifacts: list[ArtifactRead] = Field(default_factory=list)
    output_artifacts: list[ArtifactRead] = Field(default_factory=list)
    active_mode: str
    generated_data_warning: str
    created_at: datetime
    updated_at: datetime


class SimulationRunListResponse(BaseModel):
    items: list[SimulationRunRead]
    active_mode: str
    integration_enabled: bool


class IntegrationStatusResponse(BaseModel):
    integration_enabled: bool
    active_mode: Literal["disabled", "mock", "live"]
    credentials_configured: bool
    official_api_key_env: str = "SYNTHESIZE_API_KEY"
    api_key_alias_env: str = "SYNTHBIO_API_KEY"
    warning: str
