"""Experiment definition schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from hss_api.models.enums import (
    AssayType,
    DoseUnit,
    PerturbationType,
    SequencingType,
    ValidationSeverity,
)
from hss_api.schemas.ontology import OntologyMappingCreate


class DoseDefinitionIn(BaseModel):
    amount: float = Field(ge=0)
    unit: DoseUnit
    notes: str | None = None


class ExposureDefinitionIn(BaseModel):
    route: str | None = Field(default=None, max_length=128)
    duration_hours: float | None = Field(default=None, ge=0)
    regimen: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class PerturbationIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    perturbation_type: PerturbationType = PerturbationType.COMPOUND
    description: str | None = None


class ValidationIssueRead(BaseModel):
    code: str
    message: str
    severity: ValidationSeverity


class ExperimentDefinitionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    candidate_id: uuid.UUID | None = None
    organism: str | None = Field(default=None, max_length=255)
    species: OntologyMappingCreate | None = None
    tissue: OntologyMappingCreate | None = None
    cell_type: OntologyMappingCreate | None = None
    disease_state: str | None = Field(default=None, max_length=255)
    genotype: str | None = Field(default=None, max_length=255)
    perturbation: PerturbationIn | None = None
    perturbation_type: PerturbationType | None = None
    dose: DoseDefinitionIn | None = None
    exposure: ExposureDefinitionIn | None = None
    duration_hours: float | None = Field(default=None, ge=0)
    time_point_hours: float | None = None
    comparator: str | None = Field(default=None, max_length=255)
    assay: AssayType = AssayType.BULK_RNA_SEQ
    sequencing_type: SequencingType = SequencingType.NOT_APPLICABLE
    sample_count: int | None = Field(default=None, ge=1)
    replicate_info: str | None = None
    metadata_provenance: dict[str, Any] = Field(default_factory=dict)


class DoseDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: float
    unit: DoseUnit
    notes: str | None


class ExposureDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    route: str | None
    duration_hours: float | None
    regimen: str | None
    notes: str | None


class PerturbationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    perturbation_type: PerturbationType
    description: str | None


class ExperimentDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    candidate_id: uuid.UUID | None
    name: str
    organism: str | None
    species_id: uuid.UUID | None
    tissue_id: uuid.UUID | None
    cell_type_id: uuid.UUID | None
    disease_state: str | None
    genotype: str | None
    perturbation_id: uuid.UUID | None
    perturbation_type: PerturbationType | None
    dose_definition_id: uuid.UUID | None
    exposure_definition_id: uuid.UUID | None
    duration_hours: float | None
    time_point_hours: float | None
    comparator: str | None
    assay: AssayType
    sequencing_type: SequencingType
    sample_count: int | None
    replicate_info: str | None
    metadata_provenance: dict[str, Any]
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    dose: DoseDefinitionRead | None = None
    exposure: ExposureDefinitionRead | None = None
    perturbation: PerturbationRead | None = None
    validation_issues: list[ValidationIssueRead] = Field(default_factory=list)


class ExperimentDefinitionListResponse(BaseModel):
    items: list[ExperimentDefinitionRead]


class ExperimentDefinitionCreateResponse(BaseModel):
    experiment: ExperimentDefinitionRead
    rejected: bool
    validation_issues: list[ValidationIssueRead]
