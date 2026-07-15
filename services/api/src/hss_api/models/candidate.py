"""Candidate, target, and modality metadata models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from hss_api.db.base import Base
from hss_api.models.enums import (
    DevelopmentStage,
    EvidenceStatus,
    MechanismAction,
    Modality,
    ObservationStatus,
    TargetIdentifierSource,
    TargetRelationshipType,
    TargetRole,
)

if TYPE_CHECKING:
    from hss_api.models.project import Project


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    internal_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    modality: Mapped[str] = mapped_column(String(64), nullable=False, default=Modality.OTHER.value)
    development_stage: Mapped[str] = mapped_column(
        String(64), nullable=False, default=DevelopmentStage.DISCOVERY.value
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    intended_indication_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("indications.id", ondelete="SET NULL"), nullable=True
    )
    mechanism_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    route: Mapped[str | None] = mapped_column(String(128), nullable=True)
    dosing_frequency: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expected_dose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expected_exposure: Mapped[str | None] = mapped_column(String(255), nullable=True)
    structure_or_sequence_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default=EvidenceStatus.DRAFT.value
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    project: Mapped[Project] = relationship()
    compound_metadata: Mapped[CompoundMetadata | None] = relationship(
        back_populates="candidate", uselist=False, cascade="all, delete-orphan"
    )
    biologic_metadata: Mapped[BiologicMetadata | None] = relationship(
        back_populates="candidate", uselist=False, cascade="all, delete-orphan"
    )
    candidate_targets: Mapped[list[CandidateTarget]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    candidate_off_targets: Mapped[list[CandidateOffTarget]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class CompoundMetadata(Base):
    __tablename__ = "compound_metadata"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    smiles: Mapped[str | None] = mapped_column(Text, nullable=True)
    inchi_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    molecular_formula: Mapped[str | None] = mapped_column(String(128), nullable=True)
    molecular_weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    chembl_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate: Mapped[Candidate] = relationship(back_populates="compound_metadata")


class BiologicMetadata(Base):
    __tablename__ = "biologic_metadata"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    sequence_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sequence_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    isotype: Mapped[str | None] = mapped_column(String(64), nullable=True)
    amino_acid_sequence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    nucleotide_sequence_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate: Mapped[Candidate] = relationship(back_populates="biologic_metadata")


class Target(Base):
    __tablename__ = "targets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    identifier: Mapped[str] = mapped_column(String(128), nullable=False)
    identifier_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default=TargetIdentifierSource.UNKNOWN.value
    )
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recognized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate_links: Mapped[list[CandidateTarget]] = relationship(back_populates="target")


class OffTarget(Base):
    __tablename__ = "off_targets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    identifier: Mapped[str] = mapped_column(String(128), nullable=False)
    identifier_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default=TargetIdentifierSource.UNKNOWN.value
    )
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recognized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate_links: Mapped[list[CandidateOffTarget]] = relationship(back_populates="off_target")


class CandidateTarget(Base):
    __tablename__ = "candidate_targets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("targets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default=TargetRelationshipType.PRIMARY.value
    )
    role: Mapped[str] = mapped_column(String(64), nullable=False, default=TargetRole.INTENDED.value)
    mechanism: Mapped[str] = mapped_column(
        String(64), nullable=False, default=MechanismAction.OTHER.value
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_ids: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    observation_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default=ObservationStatus.INFERRED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate: Mapped[Candidate] = relationship(back_populates="candidate_targets")
    target: Mapped[Target] = relationship(back_populates="candidate_links")


class CandidateOffTarget(Base):
    __tablename__ = "candidate_off_targets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    off_target_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("off_targets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relationship_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default=TargetRelationshipType.SUSPECTED.value
    )
    role: Mapped[str] = mapped_column(
        String(64), nullable=False, default=TargetRole.OFF_TARGET.value
    )
    mechanism: Mapped[str] = mapped_column(
        String(64), nullable=False, default=MechanismAction.OTHER.value
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_ids: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    observation_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default=ObservationStatus.INFERRED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    candidate: Mapped[Candidate] = relationship(back_populates="candidate_off_targets")
    off_target: Mapped[OffTarget] = relationship(back_populates="candidate_links")
