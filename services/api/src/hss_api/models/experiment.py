"""Experiment definition and related condition entities."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from hss_api.db.base import Base
from hss_api.models.enums import AssayType, DoseUnit, PerturbationType, SequencingType

if TYPE_CHECKING:
    from hss_api.models.candidate import Candidate
    from hss_api.models.ontology import CellType, Species, Tissue
    from hss_api.models.project import Project


class Perturbation(Base):
    __tablename__ = "perturbations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    perturbation_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default=PerturbationType.COMPOUND.value
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DoseDefinition(Base):
    __tablename__ = "dose_definitions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default=DoseUnit.UM.value)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ExposureDefinition(Base):
    __tablename__ = "exposure_definitions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    route: Mapped[str | None] = mapped_column(String(128), nullable=True)
    duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    regimen: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ExperimentDefinition(Base):
    __tablename__ = "experiment_definitions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    organism: Mapped[str | None] = mapped_column(String(255), nullable=True)
    species_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("species.id", ondelete="SET NULL"), nullable=True
    )
    tissue_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tissues.id", ondelete="SET NULL"), nullable=True
    )
    cell_type_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("cell_types.id", ondelete="SET NULL"), nullable=True
    )
    disease_state: Mapped[str | None] = mapped_column(String(255), nullable=True)
    genotype: Mapped[str | None] = mapped_column(String(255), nullable=True)
    perturbation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("perturbations.id", ondelete="SET NULL"), nullable=True
    )
    perturbation_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dose_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dose_definitions.id", ondelete="SET NULL"), nullable=True
    )
    exposure_definition_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exposure_definitions.id", ondelete="SET NULL"),
        nullable=True,
    )
    duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_point_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    comparator: Mapped[str | None] = mapped_column(String(255), nullable=True)
    assay: Mapped[str] = mapped_column(
        String(64), nullable=False, default=AssayType.BULK_RNA_SEQ.value
    )
    sequencing_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default=SequencingType.NOT_APPLICABLE.value
    )
    sample_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    replicate_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_provenance: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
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
    candidate: Mapped[Candidate | None] = relationship()
    species: Mapped[Species | None] = relationship()
    tissue: Mapped[Tissue | None] = relationship()
    cell_type: Mapped[CellType | None] = relationship()
    perturbation: Mapped[Perturbation | None] = relationship()
    dose_definition: Mapped[DoseDefinition | None] = relationship()
    exposure_definition: Mapped[ExposureDefinition | None] = relationship()
