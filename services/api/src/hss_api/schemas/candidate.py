"""Candidate and target assignment schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hss_api.models.enums import (
    DevelopmentStage,
    EvidenceStatus,
    MechanismAction,
    Modality,
    ObservationStatus,
    TargetIdentifierSource,
    TargetRelationshipType,
)
from hss_api.schemas.ontology import OntologyMappingCreate


class CompoundMetadataIn(BaseModel):
    smiles: str | None = None
    inchi_key: str | None = Field(default=None, max_length=64)
    molecular_formula: str | None = Field(default=None, max_length=128)
    molecular_weight: float | None = Field(default=None, ge=0)
    chembl_id: str | None = Field(default=None, max_length=64)


class BiologicMetadataIn(BaseModel):
    sequence_type: str | None = Field(default=None, max_length=64)
    sequence_length: int | None = Field(default=None, ge=0)
    isotype: str | None = Field(default=None, max_length=64)
    amino_acid_sequence_ref: str | None = None
    nucleotide_sequence_ref: str | None = None


class CompoundMetadataRead(CompoundMetadataIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID


class BiologicMetadataRead(BiologicMetadataIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID


class CandidateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    internal_identifier: str | None = Field(default=None, max_length=128)
    modality: Modality = Modality.OTHER
    development_stage: DevelopmentStage = DevelopmentStage.DISCOVERY
    description: str | None = None
    intended_indication: OntologyMappingCreate | None = None
    mechanism_summary: str | None = None
    route: str | None = Field(default=None, max_length=128)
    dosing_frequency: str | None = Field(default=None, max_length=128)
    expected_dose: str | None = Field(default=None, max_length=255)
    expected_exposure: str | None = Field(default=None, max_length=255)
    structure_or_sequence_reference: str | None = None
    notes: str | None = None
    evidence_status: EvidenceStatus = EvidenceStatus.DRAFT
    compound_metadata: CompoundMetadataIn | None = None
    biologic_metadata: BiologicMetadataIn | None = None

    @model_validator(mode="after")
    def _modality_metadata(self) -> CandidateCreate:
        if self.modality == Modality.SMALL_MOLECULE and self.biologic_metadata is not None:
            raise ValueError("small_molecule candidates should not include biologic_metadata")
        if (
            self.modality
            in {
                Modality.ANTIBODY,
                Modality.PROTEIN,
                Modality.PEPTIDE,
                Modality.OLIGONUCLEOTIDE,
                Modality.CELL_THERAPY,
                Modality.GENE_THERAPY,
            }
            and self.compound_metadata is not None
        ):
            raise ValueError("biologic modalities should not include compound_metadata")
        return self


class CandidateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    internal_identifier: str | None = Field(default=None, max_length=128)
    modality: Modality | None = None
    development_stage: DevelopmentStage | None = None
    description: str | None = None
    intended_indication: OntologyMappingCreate | None = None
    mechanism_summary: str | None = None
    route: str | None = Field(default=None, max_length=128)
    dosing_frequency: str | None = Field(default=None, max_length=128)
    expected_dose: str | None = Field(default=None, max_length=255)
    expected_exposure: str | None = Field(default=None, max_length=255)
    structure_or_sequence_reference: str | None = None
    notes: str | None = None
    evidence_status: EvidenceStatus | None = None
    compound_metadata: CompoundMetadataIn | None = None
    biologic_metadata: BiologicMetadataIn | None = None


class TargetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    identifier: str
    identifier_source: TargetIdentifierSource
    display_name: str | None
    recognized: bool


class CandidateTargetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    target: TargetSummary
    relationship_type: TargetRelationshipType
    role: str
    mechanism: MechanismAction
    confidence: float | None
    evidence_ids: list[Any]
    observation_status: ObservationStatus
    created_at: datetime


class CandidateOffTargetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    off_target: TargetSummary
    relationship_type: TargetRelationshipType
    role: str
    mechanism: MechanismAction
    confidence: float | None
    evidence_ids: list[Any]
    observation_status: ObservationStatus
    created_at: datetime


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    internal_identifier: str | None
    modality: Modality
    development_stage: DevelopmentStage
    description: str | None
    intended_indication_id: uuid.UUID | None
    mechanism_summary: str | None
    route: str | None
    dosing_frequency: str | None
    expected_dose: str | None
    expected_exposure: str | None
    structure_or_sequence_reference: str | None
    notes: str | None
    evidence_status: EvidenceStatus
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    compound_metadata: CompoundMetadataRead | None = None
    biologic_metadata: BiologicMetadataRead | None = None
    intended_targets: list[CandidateTargetRead] = Field(default_factory=list)
    known_off_targets: list[CandidateOffTargetRead] = Field(default_factory=list)
    validation_flags: list[str] = Field(default_factory=list)


class CandidateListResponse(BaseModel):
    items: list[CandidateRead]


class TargetAssignmentCreate(BaseModel):
    identifier: str = Field(min_length=1, max_length=128)
    identifier_source: TargetIdentifierSource = TargetIdentifierSource.UNKNOWN
    display_name: str | None = Field(default=None, max_length=255)
    relationship_type: TargetRelationshipType = TargetRelationshipType.PRIMARY
    mechanism: MechanismAction = MechanismAction.OTHER
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    observation_status: ObservationStatus = ObservationStatus.INFERRED


class OffTargetAssignmentCreate(BaseModel):
    identifier: str = Field(min_length=1, max_length=128)
    identifier_source: TargetIdentifierSource = TargetIdentifierSource.UNKNOWN
    display_name: str | None = Field(default=None, max_length=255)
    relationship_type: TargetRelationshipType = TargetRelationshipType.SUSPECTED
    mechanism: MechanismAction = MechanismAction.OTHER
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    observation_status: ObservationStatus = ObservationStatus.INFERRED


class TargetAssignmentResponse(BaseModel):
    assignment: CandidateTargetRead
    unrecognized_identifier: bool = False


class OffTargetAssignmentResponse(BaseModel):
    assignment: CandidateOffTargetRead
    unrecognized_identifier: bool = False
