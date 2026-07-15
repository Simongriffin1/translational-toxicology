"""Pydantic schemas for evidence and dataset ingestion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from hss_api.models.enums import (
    ClaimNature,
    DatasetValidationStatus,
    DatasetVersionStatus,
    EvidenceType,
    IngestFileKind,
    ValidationSeverity,
)


class EvidenceCreate(BaseModel):
    evidence_type: EvidenceType
    claim_nature: ClaimNature
    title: str = Field(min_length=1, max_length=512)
    summary: str | None = None
    source_uri: str | None = None
    citation: str | None = None
    dataset_id: uuid.UUID | None = None


class EvidenceRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    organization_id: uuid.UUID
    evidence_type: EvidenceType
    claim_nature: ClaimNature
    title: str
    summary: str | None
    source_uri: str | None
    citation: str | None
    dataset_id: uuid.UUID | None
    file_artifact_id: uuid.UUID | None
    provenance: dict[str, Any]
    created_at: datetime


class EvidenceListResponse(BaseModel):
    items: list[EvidenceRead]


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    claim_nature: ClaimNature = ClaimNature.OBSERVED
    evidence_type: EvidenceType = EvidenceType.PUBLIC_DATASET


class DatasetVersionRead(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    version_number: int
    status: DatasetVersionStatus
    validation_status: DatasetValidationStatus
    orientation_inferred: str | None
    orientation_confidence: float | None
    orientation_rationale: str | None
    n_samples: int | None
    n_genes: int | None
    provenance: dict[str, Any]
    created_at: datetime


class DatasetRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: str | None
    claim_nature: ClaimNature
    evidence_type: EvidenceType
    latest_version: DatasetVersionRead | None
    created_at: datetime


class DatasetListResponse(BaseModel):
    items: list[DatasetRead]


class DatasetWizardCreateResponse(BaseModel):
    dataset: DatasetRead
    version: DatasetVersionRead


class QualityIssueRead(BaseModel):
    id: uuid.UUID
    code: str
    severity: ValidationSeverity
    message: str
    details: dict[str, Any]


class ValidationStatusResponse(BaseModel):
    dataset_id: uuid.UUID
    version_id: uuid.UUID
    validation_status: DatasetValidationStatus
    status: DatasetVersionStatus
    orientation_inferred: str | None
    orientation_confidence: float | None
    orientation_rationale: str | None
    n_samples: int | None
    n_genes: int | None
    issues: list[QualityIssueRead]


class ProblemsResponse(BaseModel):
    items: list[QualityIssueRead]


class PreviewResponse(BaseModel):
    items: list[str]
    total: int | None = None


class ProvenanceResponse(BaseModel):
    dataset_id: uuid.UUID
    version_id: uuid.UUID
    claim_nature: ClaimNature
    evidence_type: EvidenceType
    provenance: dict[str, Any]
    transformations: list[dict[str, Any]]
    file_hashes: list[str]


class UploadFileResponse(BaseModel):
    dataset_file_id: uuid.UUID
    file_artifact_id: uuid.UUID
    file_kind: IngestFileKind
    content_hash: str
    validation_status: DatasetValidationStatus
    issues: list[QualityIssueRead]
