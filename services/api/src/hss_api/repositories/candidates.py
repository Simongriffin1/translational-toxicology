"""Candidate and target assignment persistence."""

from __future__ import annotations

import uuid

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from hss_api.domain.target_identifiers import recognize_target_identifier
from hss_api.models.candidate import (
    BiologicMetadata,
    Candidate,
    CandidateOffTarget,
    CandidateTarget,
    CompoundMetadata,
    OffTarget,
    Target,
)
from hss_api.models.enums import TargetRole
from hss_api.models.ontology import Indication
from hss_api.repositories.ontology import OntologyRepository
from hss_api.schemas.candidate import (
    BiologicMetadataIn,
    CandidateCreate,
    CandidateUpdate,
    CompoundMetadataIn,
    OffTargetAssignmentCreate,
    TargetAssignmentCreate,
)


class CandidateRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._ontology = OntologyRepository(session)

    def _load_options(self) -> tuple[Any, ...]:
        return (
            selectinload(Candidate.compound_metadata),
            selectinload(Candidate.biologic_metadata),
            selectinload(Candidate.candidate_targets).selectinload(CandidateTarget.target),
            selectinload(Candidate.candidate_off_targets).selectinload(
                CandidateOffTarget.off_target
            ),
        )

    def list_for_project(self, project_id: uuid.UUID) -> list[Candidate]:
        stmt = (
            select(Candidate)
            .where(Candidate.project_id == project_id)
            .options(*self._load_options())
            .order_by(Candidate.created_at.desc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def get_in_project(self, candidate_id: uuid.UUID, project_id: uuid.UUID) -> Candidate | None:
        return self._session.scalar(
            select(Candidate)
            .where(Candidate.id == candidate_id, Candidate.project_id == project_id)
            .options(*self._load_options())
        )

    def create(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        data: CandidateCreate,
    ) -> Candidate:
        indication: Indication | None = None
        if data.intended_indication is not None:
            indication = self._ontology.create_from_schema(
                Indication,
                organization_id=organization_id,
                data=data.intended_indication,
            )

        candidate = Candidate(
            project_id=project_id,
            name=data.name,
            internal_identifier=data.internal_identifier,
            modality=data.modality.value,
            development_stage=data.development_stage.value,
            description=data.description,
            intended_indication_id=indication.id if indication else None,
            mechanism_summary=data.mechanism_summary,
            route=data.route,
            dosing_frequency=data.dosing_frequency,
            expected_dose=data.expected_dose,
            expected_exposure=data.expected_exposure,
            structure_or_sequence_reference=data.structure_or_sequence_reference,
            notes=data.notes,
            evidence_status=data.evidence_status.value,
            created_by=created_by,
        )
        self._session.add(candidate)
        self._session.flush()

        if data.compound_metadata is not None:
            self._set_compound_metadata(candidate, data.compound_metadata)
        if data.biologic_metadata is not None:
            self._set_biologic_metadata(candidate, data.biologic_metadata)

        self._session.flush()
        loaded = self.get_in_project(candidate.id, project_id)
        assert loaded is not None
        return loaded

    def update(
        self,
        candidate: Candidate,
        *,
        organization_id: uuid.UUID,
        data: CandidateUpdate,
    ) -> Candidate:
        if data.name is not None:
            candidate.name = data.name
        if data.internal_identifier is not None:
            candidate.internal_identifier = data.internal_identifier
        if data.modality is not None:
            candidate.modality = data.modality.value
        if data.development_stage is not None:
            candidate.development_stage = data.development_stage.value
        if data.description is not None:
            candidate.description = data.description
        if data.intended_indication is not None:
            indication = self._ontology.create_from_schema(
                Indication,
                organization_id=organization_id,
                data=data.intended_indication,
            )
            candidate.intended_indication_id = indication.id
        if data.mechanism_summary is not None:
            candidate.mechanism_summary = data.mechanism_summary
        if data.route is not None:
            candidate.route = data.route
        if data.dosing_frequency is not None:
            candidate.dosing_frequency = data.dosing_frequency
        if data.expected_dose is not None:
            candidate.expected_dose = data.expected_dose
        if data.expected_exposure is not None:
            candidate.expected_exposure = data.expected_exposure
        if data.structure_or_sequence_reference is not None:
            candidate.structure_or_sequence_reference = data.structure_or_sequence_reference
        if data.notes is not None:
            candidate.notes = data.notes
        if data.evidence_status is not None:
            candidate.evidence_status = data.evidence_status.value
        if data.compound_metadata is not None:
            self._set_compound_metadata(candidate, data.compound_metadata)
        if data.biologic_metadata is not None:
            self._set_biologic_metadata(candidate, data.biologic_metadata)
        self._session.flush()
        loaded = self.get_in_project(candidate.id, candidate.project_id)
        assert loaded is not None
        return loaded

    def _set_compound_metadata(self, candidate: Candidate, data: CompoundMetadataIn) -> None:
        if candidate.compound_metadata is None:
            meta = CompoundMetadata(candidate_id=candidate.id)
            self._session.add(meta)
            candidate.compound_metadata = meta
        meta = candidate.compound_metadata
        meta.smiles = data.smiles
        meta.inchi_key = data.inchi_key
        meta.molecular_formula = data.molecular_formula
        meta.molecular_weight = data.molecular_weight
        meta.chembl_id = data.chembl_id

    def _set_biologic_metadata(self, candidate: Candidate, data: BiologicMetadataIn) -> None:
        if candidate.biologic_metadata is None:
            meta = BiologicMetadata(candidate_id=candidate.id)
            self._session.add(meta)
            candidate.biologic_metadata = meta
        meta = candidate.biologic_metadata
        meta.sequence_type = data.sequence_type
        meta.sequence_length = data.sequence_length
        meta.isotype = data.isotype
        meta.amino_acid_sequence_ref = data.amino_acid_sequence_ref
        meta.nucleotide_sequence_ref = data.nucleotide_sequence_ref

    def assign_target(
        self,
        candidate: Candidate,
        *,
        organization_id: uuid.UUID,
        data: TargetAssignmentCreate,
    ) -> tuple[CandidateTarget, bool]:
        recognized = recognize_target_identifier(data.identifier, data.identifier_source)
        target = self._session.scalar(
            select(Target).where(
                Target.organization_id == organization_id,
                Target.identifier == data.identifier.strip(),
                Target.identifier_source == data.identifier_source.value,
            )
        )
        if target is None:
            target = Target(
                organization_id=organization_id,
                identifier=data.identifier.strip(),
                identifier_source=data.identifier_source.value,
                display_name=data.display_name,
                recognized=recognized,
            )
            self._session.add(target)
            self._session.flush()
        else:
            target.recognized = recognized or target.recognized
            if data.display_name:
                target.display_name = data.display_name

        link = CandidateTarget(
            candidate_id=candidate.id,
            target_id=target.id,
            relationship_type=data.relationship_type.value,
            role=TargetRole.INTENDED.value,
            mechanism=data.mechanism.value,
            confidence=data.confidence,
            evidence_ids=list(data.evidence_ids),
            observation_status=data.observation_status.value,
        )
        self._session.add(link)
        self._session.flush()
        loaded = self._session.scalar(
            select(CandidateTarget)
            .where(CandidateTarget.id == link.id)
            .options(selectinload(CandidateTarget.target))
        )
        assert loaded is not None
        return loaded, not recognized

    def assign_off_target(
        self,
        candidate: Candidate,
        *,
        organization_id: uuid.UUID,
        data: OffTargetAssignmentCreate,
    ) -> tuple[CandidateOffTarget, bool]:
        recognized = recognize_target_identifier(data.identifier, data.identifier_source)
        off = self._session.scalar(
            select(OffTarget).where(
                OffTarget.organization_id == organization_id,
                OffTarget.identifier == data.identifier.strip(),
                OffTarget.identifier_source == data.identifier_source.value,
            )
        )
        if off is None:
            off = OffTarget(
                organization_id=organization_id,
                identifier=data.identifier.strip(),
                identifier_source=data.identifier_source.value,
                display_name=data.display_name,
                recognized=recognized,
            )
            self._session.add(off)
            self._session.flush()
        else:
            off.recognized = recognized or off.recognized
            if data.display_name:
                off.display_name = data.display_name

        link = CandidateOffTarget(
            candidate_id=candidate.id,
            off_target_id=off.id,
            relationship_type=data.relationship_type.value,
            role=TargetRole.OFF_TARGET.value,
            mechanism=data.mechanism.value,
            confidence=data.confidence,
            evidence_ids=list(data.evidence_ids),
            observation_status=data.observation_status.value,
        )
        self._session.add(link)
        self._session.flush()
        loaded = self._session.scalar(
            select(CandidateOffTarget)
            .where(CandidateOffTarget.id == link.id)
            .options(selectinload(CandidateOffTarget.off_target))
        )
        assert loaded is not None
        return loaded, not recognized
