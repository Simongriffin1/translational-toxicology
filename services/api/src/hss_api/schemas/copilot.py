"""API request/response schemas for AI scientific copilot endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CopilotResponse(BaseModel):
    project_id: str
    agent: str
    payload: dict[str, Any]
    claim_boundary: str
    llm_mode: str


class ProtocolParserRequest(BaseModel):
    description: str = Field(min_length=1, max_length=20000)
    artifact_ids: list[str] = Field(default_factory=list)


class EvidenceSummarizerRequest(BaseModel):
    evidence_records: list[dict[str, Any]] = Field(default_factory=list)
    artifact_ids: list[str] = Field(default_factory=list)


class SafetyHypothesisRequest(BaseModel):
    """Aggregated stats/pathway/prio/evidence only — never raw matrices."""

    aggregates: dict[str, Any]
    allowed_evidence_ids: list[str] = Field(default_factory=list)
    artifact_ids: list[str] = Field(default_factory=list)


class ScientificCriticRequest(BaseModel):
    claims: list[dict[str, Any]]
    allowed_evidence_ids: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)


class DecisionReportRequest(BaseModel):
    critic: dict[str, Any]
    claims_by_id: dict[str, dict[str, Any]] = Field(default_factory=dict)
    artifact_ids: list[str] = Field(default_factory=list)
