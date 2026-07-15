"""Schemas for scientific analysis endpoints (Phases 6–9)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class BulkRnaSampleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample_id: str
    group: str
    evidence_kind: Literal["observed", "generated", "inferred"] = "observed"
    batch: str | None = None


class BulkRnaAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    design: Literal["observed_only", "generated_only", "side_by_side", "approved_augmented"] = (
        "observed_only"
    )
    matrix_kind: Literal["raw_counts", "normalized", "log_transformed"] = "raw_counts"
    gene_ids: list[str] = Field(min_length=2)
    samples: list[BulkRnaSampleIn] = Field(min_length=2)
    # counts[gene_index][sample_index]
    counts: list[list[float]] = Field(min_length=2)
    claim_boundary: str | None = None


class PathwayOraRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    foreground: list[str] = Field(min_length=1)
    universe: list[str] = Field(min_length=1)
    filter_description: str | None = None


class PathwayRankedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ranked_genes: list[str] = Field(min_length=1)
    scores: list[float] = Field(min_length=1)
    universe: list[str] = Field(min_length=1)


class PrioritizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tissue_id: str
    pathway_id: str | None = None
    components: dict[str, float | None]
    evidence_kinds: list[str] = Field(min_length=1)
    ood_status: Literal["none", "low", "moderate", "high"] = "none"
    minimum_evidence_met: bool = True


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context: dict[str, bool]
    constraints: dict[str, Any] | None = None


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str
    analysis_kind: str
    result: dict[str, Any]
    claim_boundary: str
