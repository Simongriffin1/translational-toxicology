"""Schemas for Phase 11 AnalysisRun result packages."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AnalysisConfigurationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    treatment_group: str = "treated"
    comparator_group: str = "control"
    group_column: str = "group"
    sample_id_column: str = "sample_id"
    batch_column: str | None = None
    evidence_kind_column: str | None = None
    design: Literal[
        "observed_only", "generated_only", "side_by_side", "approved_augmented"
    ] = "observed_only"
    matrix_kind: Literal["raw_counts", "normalized", "log_transformed"] = "raw_counts"
    pathway_method: Literal["ora", "ranked"] = "ora"
    pathway_adj_p_threshold: float = 0.1
    msp_components: dict[str, float | None] | None = None
    tissue_id: str = "unspecified"
    include_ai: bool = False
    sample_include: list[str] = Field(default_factory=list)
    sample_exclude: list[str] = Field(default_factory=list)
    recommendation_context: dict[str, bool] = Field(default_factory=dict)
    confirmed: bool = False


class AnalysisRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_ids: list[uuid.UUID] = Field(default_factory=list)
    experiment_definition_id: uuid.UUID | None = None
    dataset_version_ids: list[uuid.UUID] = Field(default_factory=list)
    simulation_run_id: uuid.UUID | None = None
    model_name: str | None = Field(default=None, max_length=255)
    model_version: str | None = Field(default=None, max_length=128)
    pipeline_version: str = Field(default="hss-pipeline-v1", max_length=64)
    run_mode: Literal["REAL_ANALYSIS", "FICTIONAL_DEMO"] | None = None
    analysis_configuration: AnalysisConfigurationSchema | dict[str, Any] | None = None
    # Deprecated: use_demo_fixture=true maps to FICTIONAL_DEMO when run_mode omitted.
    use_demo_fixture: bool | None = None
    outcome: Literal["succeeded", "partial", "failed", "empty", "pending"] = "pending"
    include_generated: bool = True
    seed: int | None = 42

    @model_validator(mode="after")
    def require_mode_or_demo_alias(self) -> AnalysisRunCreate:
        if self.run_mode is None and self.use_demo_fixture is True:
            self.run_mode = "FICTIONAL_DEMO"
        if self.run_mode is None:
            raise ValueError(
                "run_mode is required (REAL_ANALYSIS | FICTIONAL_DEMO); "
                "or set use_demo_fixture=true for FICTIONAL_DEMO compat"
            )
        if self.run_mode == "FICTIONAL_DEMO" and self.outcome == "pending":
            # Preserve prior demo default of succeeded when clients omit outcome
            # but send classic fixture create without outcome override… keep pending
            # only when explicitly requested; frontend currently sends succeeded.
            pass
        return self


class AnalysisRunRerunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_mode: Literal["REAL_ANALYSIS", "FICTIONAL_DEMO"] | None = None
    use_demo_fixture: bool | None = None
    outcome: Literal["succeeded", "partial", "failed", "empty", "pending"] = "pending"
    include_generated: bool = True
    analysis_configuration: AnalysisConfigurationSchema | dict[str, Any] | None = None

    @model_validator(mode="after")
    def map_demo_alias(self) -> AnalysisRunRerunRequest:
        if self.run_mode is None and self.use_demo_fixture is True:
            self.run_mode = "FICTIONAL_DEMO"
        return self


class AnalysisConfigPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version_ids: list[uuid.UUID] = Field(default_factory=list)
    analysis_configuration: AnalysisConfigurationSchema | dict[str, Any]


class AnalysisConfigValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis_configuration: AnalysisConfigurationSchema | dict[str, Any]
    require_confirmed: bool = False


class AnalysisRunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    project_id: uuid.UUID
    organization_id: uuid.UUID
    status: str
    run_mode: str
    version: int
    version_group_id: uuid.UUID
    parent_run_id: uuid.UUID | None
    immutable: bool
    candidate_ids: list[str]
    experiment_definition_id: uuid.UUID | None
    dataset_version_ids: list[str]
    simulation_run_id: uuid.UUID | None
    model_name: str | None
    model_version: str | None
    pipeline_version: str
    analysis_configuration: dict[str, Any] = Field(default_factory=dict)
    evidence_composition: dict[str, Any]
    uncertainty_status: str
    warnings: list[Any]
    error_message: str | None
    has_report: bool
    audit_path: str
    reproducibility: dict[str, Any]
    input_hashes: list[Any]
    output_hashes: list[Any]
    processing_steps: list[Any]
    seed: int | None
    cancel_requested: bool = False
    job_id: uuid.UUID | None = None
    created_at: datetime
    completed_at: datetime | None
    claim_boundary: str


class AnalysisRunRead(AnalysisRunSummary):
    qc_payload: dict[str, Any] | None = None
    expression_payload: dict[str, Any] | None = None
    pathway_payload: dict[str, Any] | None = None
    safety_payload: dict[str, Any] | None = None
    recommendations_payload: dict[str, Any] | None = None
    critic_payload: dict[str, Any] | None = None
    available_tables: list[str] = Field(default_factory=list)
    available_sections: list[str] = Field(default_factory=list)


class AnalysisRunListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AnalysisRunSummary]


class AnalysisRunStageRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    stage_name: str
    status: str
    sequence: int
    started_at: datetime | None
    completed_at: datetime | None
    pipeline_version: str | None
    method_version: str | None
    warnings: list[Any] = Field(default_factory=list)
    limitations: list[Any] = Field(default_factory=list)
    failure_category: str | None = None
    failure_message: str | None = None
    diagnostic_ref: str | None = None


class AnalysisRunStagesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: uuid.UUID
    items: list[AnalysisRunStageRead]


class AnalysisReproducibilityResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: uuid.UUID
    run_mode: str
    reproducibility: dict[str, Any]
    input_hashes: list[Any]
    output_hashes: list[Any]
    processing_steps: list[Any]
    pipeline_version: str
    analysis_configuration: dict[str, Any]


class AnalysisSectionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: uuid.UUID
    section: str
    payload: dict[str, Any] | None
    empty: bool
    claim_boundary: str
    download_table: str | None = None


class ReportHtmlResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: uuid.UUID
    html: str
    generated_at: datetime | None
    section_count: int = 15
    pdf_available: bool = False


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    organization_id: uuid.UUID | None
    action: str
    target_type: str
    target_id: str
    request_id: str | None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditEventListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AuditEventRead]


class AdminModelItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_name: str
    provider_mode: str
    model_id: str
    family: str
    modality: str
    is_enabled: bool


class AdminModelListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AdminModelItem]
