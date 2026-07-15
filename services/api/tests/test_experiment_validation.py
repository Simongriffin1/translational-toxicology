from __future__ import annotations

from hss_api.domain.experiment_validation import validate_experiment_definition
from hss_api.models.enums import MappingStatus, ValidationSeverity


def test_missing_comparator_rejected() -> None:
    result = validate_experiment_definition(
        comparator=None,
        dose_unit="uM",
        time_point_hours=24,
        duration_hours=24,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=6,
        perturbation_type="compound",
        organism="human",
    )
    assert result.rejected
    assert any(i.code == "missing_comparator" for i in result.issues)


def test_negative_time_point_rejected() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="uM",
        time_point_hours=-1,
        duration_hours=24,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=6,
        perturbation_type="compound",
        organism=None,
    )
    assert any(i.code == "negative_time_point" for i in result.issues)


def test_invalid_dose_unit_rejected() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="bananas",
        time_point_hours=1,
        duration_hours=1,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=3,
        perturbation_type="compound",
        organism=None,
    )
    assert any(i.code == "invalid_dose_unit" for i in result.issues)


def test_unsupported_species_rejected() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="uM",
        time_point_hours=1,
        duration_hours=1,
        species_canonical="xenopus laevis",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=3,
        perturbation_type="compound",
        organism=None,
    )
    assert any(i.code == "unsupported_species" for i in result.issues)


def test_rna_seq_requires_sequencing_type() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="uM",
        time_point_hours=1,
        duration_hours=1,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="not_applicable",
        sample_count=3,
        perturbation_type="compound",
        organism=None,
    )
    assert any(i.code == "unsupported_assay_combination" for i in result.issues)
    assert result.rejected


def test_unresolved_species_flagged() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="uM",
        time_point_hours=1,
        duration_hours=1,
        species_canonical=None,
        species_mapping_status=MappingStatus.UNRESOLVED,
        assay="qpcr",
        sequencing_type="not_applicable",
        sample_count=3,
        perturbation_type="compound",
        organism=None,
    )
    assert not result.rejected
    assert result.flagged
    assert any(
        i.code == "species_mapping_unresolved" and i.severity is ValidationSeverity.FLAG
        for i in result.issues
    )
