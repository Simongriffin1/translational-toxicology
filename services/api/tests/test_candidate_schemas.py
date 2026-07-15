from __future__ import annotations

import pytest
from pydantic import ValidationError

from hss_api.schemas.candidate import CandidateCreate
from hss_api.schemas.experiment import ExperimentDefinitionCreate
from hss_api.schemas.ontology import OntologyMappingCreate


def test_candidate_modality_enum() -> None:
    created = CandidateCreate(name="X", modality="oligonucleotide")
    assert created.modality.value == "oligonucleotide"


def test_small_molecule_rejects_biologic_metadata() -> None:
    with pytest.raises(ValidationError):
        CandidateCreate(
            name="X",
            modality="small_molecule",
            biologic_metadata={"sequence_type": "protein"},
        )


def test_ontology_create_requires_source_for_canonical() -> None:
    with pytest.raises(ValidationError):
        OntologyMappingCreate(
            original_user_text="liver",
            canonical_value="liver",
            mapping_status="provisional",
        )


def test_experiment_schema_accepts_core_fields() -> None:
    created = ExperimentDefinitionCreate(
        name="E1",
        comparator="vehicle",
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        time_point_hours=6,
        sample_count=4,
        dose={"amount": 1.0, "unit": "uM"},
    )
    assert created.dose is not None
    assert created.dose.unit.value == "uM"
