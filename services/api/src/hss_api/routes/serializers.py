"""Shared response serialization helpers for Phase 3 entities."""

from __future__ import annotations

from typing import Any

from hss_api.domain.experiment_validation import ValidationIssue
from hss_api.models.candidate import Candidate, CandidateOffTarget, CandidateTarget
from hss_api.models.experiment import ExperimentDefinition
from hss_api.models.ontology import CellType, Indication, Species, Tissue
from hss_api.schemas.candidate import (
    BiologicMetadataRead,
    CandidateOffTargetRead,
    CandidateRead,
    CandidateTargetRead,
    CompoundMetadataRead,
)
from hss_api.schemas.experiment import (
    DoseDefinitionRead,
    ExperimentDefinitionRead,
    ExposureDefinitionRead,
    PerturbationRead,
    ValidationIssueRead,
)
from hss_api.schemas.ontology import OntologyMappingRead


def serialize_candidate_target(link: CandidateTarget) -> CandidateTargetRead:
    payload: dict[str, Any] = {
        "id": link.id,
        "candidate_id": link.candidate_id,
        "target": link.target,
        "relationship_type": link.relationship_type,
        "role": link.role,
        "mechanism": link.mechanism,
        "confidence": link.confidence,
        "evidence_ids": list(link.evidence_ids or []),
        "observation_status": link.observation_status,
        "created_at": link.created_at,
    }
    return CandidateTargetRead.model_validate(payload)


def serialize_candidate_off_target(link: CandidateOffTarget) -> CandidateOffTargetRead:
    payload: dict[str, Any] = {
        "id": link.id,
        "candidate_id": link.candidate_id,
        "off_target": {
            "id": link.off_target.id,
            "identifier": link.off_target.identifier,
            "identifier_source": link.off_target.identifier_source,
            "display_name": link.off_target.display_name,
            "recognized": link.off_target.recognized,
        },
        "relationship_type": link.relationship_type,
        "role": link.role,
        "mechanism": link.mechanism,
        "confidence": link.confidence,
        "evidence_ids": list(link.evidence_ids or []),
        "observation_status": link.observation_status,
        "created_at": link.created_at,
    }
    return CandidateOffTargetRead.model_validate(payload)


def serialize_candidate(
    candidate: Candidate, *, validation_flags: list[str] | None = None
) -> CandidateRead:
    payload: dict[str, Any] = {
        "id": candidate.id,
        "project_id": candidate.project_id,
        "name": candidate.name,
        "internal_identifier": candidate.internal_identifier,
        "modality": candidate.modality,
        "development_stage": candidate.development_stage,
        "description": candidate.description,
        "intended_indication_id": candidate.intended_indication_id,
        "mechanism_summary": candidate.mechanism_summary,
        "route": candidate.route,
        "dosing_frequency": candidate.dosing_frequency,
        "expected_dose": candidate.expected_dose,
        "expected_exposure": candidate.expected_exposure,
        "structure_or_sequence_reference": candidate.structure_or_sequence_reference,
        "notes": candidate.notes,
        "evidence_status": candidate.evidence_status,
        "created_by": candidate.created_by,
        "created_at": candidate.created_at,
        "updated_at": candidate.updated_at,
        "compound_metadata": (
            CompoundMetadataRead.model_validate(candidate.compound_metadata)
            if candidate.compound_metadata
            else None
        ),
        "biologic_metadata": (
            BiologicMetadataRead.model_validate(candidate.biologic_metadata)
            if candidate.biologic_metadata
            else None
        ),
        "intended_targets": [serialize_candidate_target(t) for t in candidate.candidate_targets],
        "known_off_targets": [
            serialize_candidate_off_target(t) for t in candidate.candidate_off_targets
        ],
        "validation_flags": validation_flags or [],
    }
    return CandidateRead.model_validate(payload)


def serialize_validation_issues(issues: list[ValidationIssue]) -> list[ValidationIssueRead]:
    return [
        ValidationIssueRead(code=i.code, message=i.message, severity=i.severity) for i in issues
    ]


def serialize_experiment(
    experiment: ExperimentDefinition,
    *,
    validation_issues: list[ValidationIssue] | None = None,
) -> ExperimentDefinitionRead:
    payload: dict[str, Any] = {
        "id": experiment.id,
        "project_id": experiment.project_id,
        "candidate_id": experiment.candidate_id,
        "name": experiment.name,
        "organism": experiment.organism,
        "species_id": experiment.species_id,
        "tissue_id": experiment.tissue_id,
        "cell_type_id": experiment.cell_type_id,
        "disease_state": experiment.disease_state,
        "genotype": experiment.genotype,
        "perturbation_id": experiment.perturbation_id,
        "perturbation_type": experiment.perturbation_type,
        "dose_definition_id": experiment.dose_definition_id,
        "exposure_definition_id": experiment.exposure_definition_id,
        "duration_hours": experiment.duration_hours,
        "time_point_hours": experiment.time_point_hours,
        "comparator": experiment.comparator,
        "assay": experiment.assay,
        "sequencing_type": experiment.sequencing_type,
        "sample_count": experiment.sample_count,
        "replicate_info": experiment.replicate_info,
        "metadata_provenance": dict(experiment.metadata_provenance or {}),
        "created_by": experiment.created_by,
        "created_at": experiment.created_at,
        "updated_at": experiment.updated_at,
        "dose": (
            DoseDefinitionRead.model_validate(experiment.dose_definition)
            if experiment.dose_definition
            else None
        ),
        "exposure": (
            ExposureDefinitionRead.model_validate(experiment.exposure_definition)
            if experiment.exposure_definition
            else None
        ),
        "perturbation": (
            PerturbationRead.model_validate(experiment.perturbation)
            if experiment.perturbation
            else None
        ),
        "validation_issues": serialize_validation_issues(validation_issues or []),
    }
    return ExperimentDefinitionRead.model_validate(payload)


def serialize_ontology_mapping(
    entity: Indication | Tissue | CellType | Species,
) -> OntologyMappingRead:
    return OntologyMappingRead.model_validate(entity)
