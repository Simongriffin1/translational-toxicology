"""Experiment definition validation: reject or flag unsafe/incomplete metadata."""

from __future__ import annotations

from dataclasses import dataclass

from hss_api.domain.dose_units import is_valid_dose_unit
from hss_api.models.enums import AssayType, MappingStatus, SequencingType, ValidationSeverity

SUPPORTED_SPECIES_CANONICAL: frozenset[str] = frozenset(
    {
        "homo sapiens",
        "human",
        "mus musculus",
        "mouse",
        "rattus norvegicus",
        "rat",
        "macaca fascicularis",
        "cynomolgus",
        "canis lupus familiaris",
        "dog",
    }
)


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    message: str
    severity: ValidationSeverity


@dataclass(frozen=True, slots=True)
class ExperimentValidationResult:
    issues: list[ValidationIssue]

    @property
    def rejected(self) -> bool:
        return any(i.severity == ValidationSeverity.REJECT for i in self.issues)

    @property
    def flagged(self) -> bool:
        return any(i.severity == ValidationSeverity.FLAG for i in self.issues)


def validate_experiment_definition(
    *,
    comparator: str | None,
    dose_unit: str | None,
    time_point_hours: float | None,
    duration_hours: float | None,
    species_canonical: str | None,
    species_mapping_status: MappingStatus | str | None,
    assay: str,
    sequencing_type: str,
    sample_count: int | None,
    perturbation_type: str | None,
    organism: str | None,
) -> ExperimentValidationResult:
    issues: list[ValidationIssue] = []

    if comparator is None or not str(comparator).strip():
        issues.append(
            ValidationIssue(
                code="missing_comparator",
                message="comparator is required (e.g. vehicle, untreated, time-matched control)",
                severity=ValidationSeverity.REJECT,
            )
        )

    if dose_unit is not None and not is_valid_dose_unit(dose_unit):
        issues.append(
            ValidationIssue(
                code="invalid_dose_unit",
                message=f"invalid dose unit: {dose_unit!r}",
                severity=ValidationSeverity.REJECT,
            )
        )

    if time_point_hours is not None and time_point_hours < 0:
        issues.append(
            ValidationIssue(
                code="negative_time_point",
                message="time_point_hours must be non-negative",
                severity=ValidationSeverity.REJECT,
            )
        )

    if duration_hours is not None and duration_hours < 0:
        issues.append(
            ValidationIssue(
                code="negative_duration",
                message="duration_hours must be non-negative",
                severity=ValidationSeverity.REJECT,
            )
        )

    status = (
        MappingStatus(species_mapping_status)
        if isinstance(species_mapping_status, str)
        else species_mapping_status
    )
    if status is not None and status != MappingStatus.MAPPED:
        issues.append(
            ValidationIssue(
                code="species_mapping_unresolved",
                message="species ontology mapping is not fully resolved",
                severity=ValidationSeverity.FLAG,
            )
        )
    if species_canonical is not None:
        if species_canonical.strip().lower() not in SUPPORTED_SPECIES_CANONICAL:
            issues.append(
                ValidationIssue(
                    code="unsupported_species",
                    message=f"unsupported species canonical value: {species_canonical!r}",
                    severity=ValidationSeverity.REJECT,
                )
            )

    try:
        assay_enum = AssayType(assay)
    except ValueError:
        issues.append(
            ValidationIssue(
                code="unsupported_assay",
                message=f"unsupported assay: {assay!r}",
                severity=ValidationSeverity.REJECT,
            )
        )
        return ExperimentValidationResult(issues=issues)

    try:
        seq_enum = SequencingType(sequencing_type)
    except ValueError:
        issues.append(
            ValidationIssue(
                code="unsupported_sequencing_type",
                message=f"unsupported sequencing_type: {sequencing_type!r}",
                severity=ValidationSeverity.REJECT,
            )
        )
        return ExperimentValidationResult(issues=issues)

    if assay_enum in {AssayType.BULK_RNA_SEQ, AssayType.SINGLE_CELL_RNA_SEQ}:
        if seq_enum == SequencingType.NOT_APPLICABLE:
            issues.append(
                ValidationIssue(
                    code="unsupported_assay_combination",
                    message="RNA-seq assays require a concrete sequencing_type",
                    severity=ValidationSeverity.REJECT,
                )
            )
    if assay_enum == AssayType.QPCR and seq_enum not in {
        SequencingType.NOT_APPLICABLE,
        SequencingType.OTHER,
    }:
        issues.append(
            ValidationIssue(
                code="unsupported_assay_combination",
                message="qPCR should not specify high-throughput sequencing_type",
                severity=ValidationSeverity.FLAG,
            )
        )
    if assay_enum == AssayType.PROTEOMICS and seq_enum not in {
        SequencingType.NOT_APPLICABLE,
        SequencingType.OTHER,
    }:
        issues.append(
            ValidationIssue(
                code="unsupported_assay_combination",
                message="proteomics with sequencing_type is contradictory",
                severity=ValidationSeverity.REJECT,
            )
        )

    if sample_count is not None and sample_count < 1:
        issues.append(
            ValidationIssue(
                code="invalid_sample_count",
                message="sample_count must be >= 1 when provided",
                severity=ValidationSeverity.REJECT,
            )
        )

    if (
        organism
        and species_canonical
        and organism.strip().lower() not in species_canonical.strip().lower()
        and species_canonical.strip().lower() not in organism.strip().lower()
    ):
        issues.append(
            ValidationIssue(
                code="contradictory_experiment_metadata",
                message="organism text contradicts mapped species canonical value",
                severity=ValidationSeverity.FLAG,
            )
        )

    if (
        perturbation_type == "vehicle"
        and dose_unit is not None
        and dose_unit not in {"percent", "other"}
    ):
        issues.append(
            ValidationIssue(
                code="contradictory_experiment_metadata",
                message="vehicle perturbation with a molar/mass dose unit is contradictory",
                severity=ValidationSeverity.FLAG,
            )
        )

    if assay_enum == AssayType.OTHER:
        issues.append(
            ValidationIssue(
                code="unsupported_assay",
                message="assay 'other' is flagged for reviewer attention",
                severity=ValidationSeverity.FLAG,
            )
        )

    return ExperimentValidationResult(issues=issues)
