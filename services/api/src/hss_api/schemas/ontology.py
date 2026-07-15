"""Ontology mapping schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hss_api.domain.ontology_mapping import assert_canonical_not_from_free_text_alone
from hss_api.models.enums import MappingStatus, ReviewerApprovalStatus


class OntologyMappingCreate(BaseModel):
    original_user_text: str = Field(min_length=1)
    display_label: str | None = Field(default=None, max_length=255)
    canonical_value: str | None = Field(default=None, max_length=255)
    source_ontology: str | None = Field(default=None, max_length=128)
    ontology_id: str | None = Field(default=None, max_length=128)
    mapping_status: MappingStatus = MappingStatus.UNRESOLVED
    mapping_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    reviewer_approval_status: ReviewerApprovalStatus = ReviewerApprovalStatus.PENDING

    @model_validator(mode="after")
    def _guard_canonical(self) -> OntologyMappingCreate:
        assert_canonical_not_from_free_text_alone(
            original_user_text=self.original_user_text,
            canonical_value=self.canonical_value,
            source_ontology=self.source_ontology,
            mapping_status=self.mapping_status,
        )
        if self.canonical_value is not None and (not self.source_ontology or not self.ontology_id):
            raise ValueError("canonical_value requires source_ontology and ontology_id")
        return self


class OntologyMappingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    canonical_value: str | None
    source_ontology: str | None
    ontology_id: str | None
    display_label: str
    original_user_text: str
    mapping_status: MappingStatus
    mapping_confidence: float | None
    reviewer_approval_status: ReviewerApprovalStatus
    created_at: datetime
    updated_at: datetime


class OntologyMappingListResponse(BaseModel):
    items: list[OntologyMappingRead]


class OntologyMappingResolve(BaseModel):
    canonical_value: str = Field(min_length=1, max_length=255)
    source_ontology: str = Field(min_length=1, max_length=128)
    ontology_id: str = Field(min_length=1, max_length=128)
    mapping_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    display_label: str | None = Field(default=None, max_length=255)
    approve: bool = False


class UnresolvedOntologyItem(OntologyMappingRead):
    entity_type: str


class UnresolvedOntologyListResponse(BaseModel):
    items: list[UnresolvedOntologyItem]
