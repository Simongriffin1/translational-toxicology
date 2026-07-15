"""Experiment definition persistence."""

from __future__ import annotations

import uuid

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from hss_api.domain.experiment_validation import (
    ExperimentValidationResult,
    validate_experiment_definition,
)
from hss_api.models.candidate import Candidate
from hss_api.models.enums import MappingStatus
from hss_api.models.experiment import (
    DoseDefinition,
    ExperimentDefinition,
    ExposureDefinition,
    Perturbation,
)
from hss_api.models.ontology import CellType, Species, Tissue
from hss_api.repositories.ontology import OntologyRepository
from hss_api.schemas.experiment import ExperimentDefinitionCreate


class ExperimentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._ontology = OntologyRepository(session)

    def _load_options(self) -> tuple[Any, ...]:
        return (
            selectinload(ExperimentDefinition.dose_definition),
            selectinload(ExperimentDefinition.exposure_definition),
            selectinload(ExperimentDefinition.perturbation),
            selectinload(ExperimentDefinition.species),
            selectinload(ExperimentDefinition.tissue),
            selectinload(ExperimentDefinition.cell_type),
        )

    def list_for_project(self, project_id: uuid.UUID) -> list[ExperimentDefinition]:
        stmt = (
            select(ExperimentDefinition)
            .where(ExperimentDefinition.project_id == project_id)
            .options(*self._load_options())
            .order_by(ExperimentDefinition.created_at.desc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def get_in_project(
        self, experiment_id: uuid.UUID, project_id: uuid.UUID
    ) -> ExperimentDefinition | None:
        return self._session.scalar(
            select(ExperimentDefinition)
            .where(
                ExperimentDefinition.id == experiment_id,
                ExperimentDefinition.project_id == project_id,
            )
            .options(*self._load_options())
        )

    def validate_create(self, data: ExperimentDefinitionCreate) -> ExperimentValidationResult:
        dose_unit = data.dose.unit.value if data.dose else None
        species_status = data.species.mapping_status if data.species else None
        species_canonical = data.species.canonical_value if data.species else None
        pert_type = (
            data.perturbation.perturbation_type.value
            if data.perturbation is not None
            else (data.perturbation_type.value if data.perturbation_type else None)
        )
        return validate_experiment_definition(
            comparator=data.comparator,
            dose_unit=dose_unit,
            time_point_hours=data.time_point_hours,
            duration_hours=data.duration_hours,
            species_canonical=species_canonical,
            species_mapping_status=species_status,
            assay=data.assay.value,
            sequencing_type=data.sequencing_type.value,
            sample_count=data.sample_count,
            perturbation_type=pert_type,
            organism=data.organism,
        )

    def create(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        data: ExperimentDefinitionCreate,
    ) -> tuple[ExperimentDefinition | None, ExperimentValidationResult]:
        if data.candidate_id is not None:
            candidate = self._session.scalar(
                select(Candidate).where(
                    Candidate.id == data.candidate_id,
                    Candidate.project_id == project_id,
                )
            )
            if candidate is None:
                raise LookupError("candidate not found in project")

        validation = self.validate_create(data)
        if validation.rejected:
            return None, validation

        species: Species | None = None
        tissue: Tissue | None = None
        cell_type: CellType | None = None
        if data.species is not None:
            species = self._ontology.create_from_schema(
                Species, organization_id=organization_id, data=data.species
            )
        if data.tissue is not None:
            tissue = self._ontology.create_from_schema(
                Tissue, organization_id=organization_id, data=data.tissue
            )
        if data.cell_type is not None:
            cell_type = self._ontology.create_from_schema(
                CellType, organization_id=organization_id, data=data.cell_type
            )

        dose: DoseDefinition | None = None
        if data.dose is not None:
            dose = DoseDefinition(
                organization_id=organization_id,
                amount=data.dose.amount,
                unit=data.dose.unit.value,
                notes=data.dose.notes,
            )
            self._session.add(dose)

        exposure: ExposureDefinition | None = None
        if data.exposure is not None:
            exposure = ExposureDefinition(
                organization_id=organization_id,
                route=data.exposure.route,
                duration_hours=data.exposure.duration_hours,
                regimen=data.exposure.regimen,
                notes=data.exposure.notes,
            )
            self._session.add(exposure)

        perturbation: Perturbation | None = None
        if data.perturbation is not None:
            perturbation = Perturbation(
                organization_id=organization_id,
                name=data.perturbation.name,
                perturbation_type=data.perturbation.perturbation_type.value,
                description=data.perturbation.description,
            )
            self._session.add(perturbation)

        self._session.flush()

        pert_type = (
            data.perturbation.perturbation_type.value
            if data.perturbation is not None
            else (data.perturbation_type.value if data.perturbation_type else None)
        )

        species_status = MappingStatus(species.mapping_status) if species is not None else None
        species_canonical = species.canonical_value if species is not None else None
        post_validation = validate_experiment_definition(
            comparator=data.comparator,
            dose_unit=data.dose.unit.value if data.dose else None,
            time_point_hours=data.time_point_hours,
            duration_hours=data.duration_hours,
            species_canonical=species_canonical,
            species_mapping_status=species_status,
            assay=data.assay.value,
            sequencing_type=data.sequencing_type.value,
            sample_count=data.sample_count,
            perturbation_type=pert_type,
            organism=data.organism,
        )
        if post_validation.rejected:
            return None, post_validation

        experiment = ExperimentDefinition(
            project_id=project_id,
            candidate_id=data.candidate_id,
            name=data.name,
            organism=data.organism,
            species_id=species.id if species else None,
            tissue_id=tissue.id if tissue else None,
            cell_type_id=cell_type.id if cell_type else None,
            disease_state=data.disease_state,
            genotype=data.genotype,
            perturbation_id=perturbation.id if perturbation else None,
            perturbation_type=pert_type,
            dose_definition_id=dose.id if dose else None,
            exposure_definition_id=exposure.id if exposure else None,
            duration_hours=data.duration_hours,
            time_point_hours=data.time_point_hours,
            comparator=data.comparator,
            assay=data.assay.value,
            sequencing_type=data.sequencing_type.value,
            sample_count=data.sample_count,
            replicate_info=data.replicate_info,
            metadata_provenance=dict(data.metadata_provenance),
            created_by=created_by,
        )
        self._session.add(experiment)
        self._session.flush()
        loaded = self.get_in_project(experiment.id, project_id)
        assert loaded is not None
        return loaded, post_validation
