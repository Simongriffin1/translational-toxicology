"""Ontology-mapped reference entities.

Canonical values are only stored when mapping_status is mapped (and typically
reviewer-approved). User free text lives in original_user_text and must never
silently become canonical_value.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from hss_api.db.base import Base
from hss_api.models.enums import MappingStatus, ReviewerApprovalStatus


class OntologyMappedMixin:
    """Shared ontology mapping columns (not a concrete table)."""

    canonical_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_ontology: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ontology_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    display_label: Mapped[str] = mapped_column(String(255), nullable=False)
    original_user_text: Mapped[str] = mapped_column(Text, nullable=False)
    mapping_status: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=MappingStatus.UNRESOLVED.value,
        index=True,
    )
    mapping_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    reviewer_approval_status: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=ReviewerApprovalStatus.PENDING.value,
    )


class Indication(OntologyMappedMixin, Base):
    __tablename__ = "indications"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Tissue(OntologyMappedMixin, Base):
    __tablename__ = "tissues"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class CellType(OntologyMappedMixin, Base):
    __tablename__ = "cell_types"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Species(OntologyMappedMixin, Base):
    __tablename__ = "species"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
