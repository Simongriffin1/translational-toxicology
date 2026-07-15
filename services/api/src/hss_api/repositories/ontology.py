"""Ontology mapping persistence."""

from __future__ import annotations

import uuid
from typing import TypeVar, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.domain.ontology_mapping import (
    OntologyMappingState,
    apply_provisional_mapping,
    approve_mapping,
    create_unresolved_from_user_text,
    reject_mapping,
)
from hss_api.models.enums import MappingStatus, ReviewerApprovalStatus
from hss_api.models.ontology import CellType, Indication, Species, Tissue
from hss_api.schemas.ontology import OntologyMappingCreate, OntologyMappingResolve

OntologyEntity = TypeVar("OntologyEntity", Indication, Tissue, CellType, Species)

_ENTITY_TYPES: dict[str, type[Indication] | type[Tissue] | type[CellType] | type[Species]] = {
    "indication": Indication,
    "tissue": Tissue,
    "cell_type": CellType,
    "species": Species,
}


class OntologyRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_from_schema(
        self,
        entity_cls: type[OntologyEntity],
        *,
        organization_id: uuid.UUID,
        data: OntologyMappingCreate,
    ) -> OntologyEntity:
        if data.mapping_status == MappingStatus.UNRESOLVED or data.canonical_value is None:
            state = create_unresolved_from_user_text(data.original_user_text)
            if data.display_label:
                state = OntologyMappingState(
                    original_user_text=state.original_user_text,
                    display_label=data.display_label,
                    mapping_status=state.mapping_status,
                    reviewer_approval_status=state.reviewer_approval_status,
                    canonical_value=None,
                    source_ontology=None,
                    ontology_id=None,
                    mapping_confidence=None,
                )
        else:
            base = create_unresolved_from_user_text(data.original_user_text)
            state = apply_provisional_mapping(
                base,
                canonical_value=data.canonical_value,
                source_ontology=data.source_ontology or "",
                ontology_id=data.ontology_id or "",
                mapping_confidence=data.mapping_confidence,
                display_label=data.display_label,
            )
            if data.mapping_status == MappingStatus.MAPPED or (
                data.reviewer_approval_status == ReviewerApprovalStatus.APPROVED
            ):
                state = approve_mapping(state)
            elif data.mapping_status == MappingStatus.REJECTED:
                state = reject_mapping(state)

        entity = entity_cls(
            organization_id=organization_id,
            canonical_value=state.canonical_value,
            source_ontology=state.source_ontology,
            ontology_id=state.ontology_id,
            display_label=state.display_label,
            original_user_text=state.original_user_text,
            mapping_status=state.mapping_status.value,
            mapping_confidence=state.mapping_confidence,
            reviewer_approval_status=state.reviewer_approval_status.value,
        )
        self._session.add(entity)
        self._session.flush()
        return entity

    def list_unresolved(
        self,
        organization_id: uuid.UUID,
    ) -> list[tuple[str, Indication | Tissue | CellType | Species]]:
        results: list[tuple[str, Indication | Tissue | CellType | Species]] = []
        unresolved = {
            MappingStatus.UNRESOLVED.value,
            MappingStatus.PROVISIONAL.value,
        }
        for kind, cls in _ENTITY_TYPES.items():
            rows = list(
                self._session.scalars(
                    select(cls).where(
                        cls.organization_id == organization_id,
                        cls.mapping_status.in_(unresolved),
                    )
                ).all()
            )
            for row in rows:
                results.append((kind, cast(Indication | Tissue | CellType | Species, row)))
        return results

    def resolve(
        self,
        entity: Indication | Tissue | CellType | Species,
        data: OntologyMappingResolve,
    ) -> Indication | Tissue | CellType | Species:
        state = OntologyMappingState(
            original_user_text=entity.original_user_text,
            display_label=entity.display_label,
            mapping_status=MappingStatus(entity.mapping_status),
            reviewer_approval_status=ReviewerApprovalStatus(entity.reviewer_approval_status),
            canonical_value=entity.canonical_value,
            source_ontology=entity.source_ontology,
            ontology_id=entity.ontology_id,
            mapping_confidence=entity.mapping_confidence,
        )
        state = apply_provisional_mapping(
            state,
            canonical_value=data.canonical_value,
            source_ontology=data.source_ontology,
            ontology_id=data.ontology_id,
            mapping_confidence=data.mapping_confidence,
            display_label=data.display_label,
        )
        if data.approve:
            state = approve_mapping(state)
        entity.canonical_value = state.canonical_value
        entity.source_ontology = state.source_ontology
        entity.ontology_id = state.ontology_id
        entity.display_label = state.display_label
        entity.mapping_status = state.mapping_status.value
        entity.mapping_confidence = state.mapping_confidence
        entity.reviewer_approval_status = state.reviewer_approval_status.value
        self._session.flush()
        return entity

    def get_typed(
        self,
        entity_type: str,
        entity_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> Indication | Tissue | CellType | Species | None:
        cls = _ENTITY_TYPES.get(entity_type)
        if cls is None:
            return None
        entity = self._session.scalar(
            select(cls).where(cls.id == entity_id, cls.organization_id == organization_id)
        )
        return cast(Indication | Tissue | CellType | Species | None, entity)
