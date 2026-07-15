"""Ingest types: claim nature, evidence catalog, validation outcomes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any, Literal


class ClaimNature(StrEnum):
    """Mandatory claim nature on every evidence record."""

    OBSERVED = "observed"
    GENERATED = "generated"
    INFERRED = "inferred"
    EXTERNAL_ASSERTION = "external_assertion"
    USER_SUPPLIED_CLAIM = "user_supplied_claim"


class EvidenceType(StrEnum):
    PUBLICATION = "publication"
    REGULATORY_DOCUMENT = "regulatory_document"
    PUBLIC_DATASET = "public_dataset"
    INTERNAL_EXPERIMENT = "internal_experiment"
    ANIMAL_FINDING = "animal_finding"
    IN_VITRO_FINDING = "in_vitro_finding"
    CLINICAL_OBSERVATION = "clinical_observation"
    USER_NOTE = "user_note"
    MODEL_OUTPUT = "model_output"
    GENERATED_DATASET = "generated_dataset"


class IngestFileKind(StrEnum):
    BULK_EXPRESSION = "bulk_expression"
    SAMPLE_METADATA = "sample_metadata"
    EXPERIMENT_METADATA_JSON = "experiment_metadata_json"
    H5AD_STUB = "h5ad_stub"


class ValidationSeverity(StrEnum):
    REJECT = "reject"
    FLAG = "flag"
    INFO = "info"


class ValidationStatus(StrEnum):
    PENDING = "pending"
    VALIDATING = "validating"
    PASSED = "passed"
    PASSED_WITH_FLAGS = "passed_with_flags"
    FAILED = "failed"


class MatrixOrientation(StrEnum):
    GENES_AS_ROWS = "genes_as_rows"
    SAMPLES_AS_ROWS = "samples_as_rows"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    severity: ValidationSeverity
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "details": self.details,
        }


@dataclass(frozen=True, slots=True)
class OrientationInference:
    """Orientation is never applied silently — callers must surface this to users."""

    inferred: MatrixOrientation
    confidence: float
    rationale: str
    applied: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"inferred": self.inferred.value}


@dataclass(frozen=True, slots=True)
class TabularParseResult:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    delimiter: Literal[",", "\t"]
    encoding: str
    n_rows: int
    n_cols: int


@dataclass(frozen=True, slots=True)
class ExpressionMatrixPreview:
    sample_ids: tuple[str, ...]
    gene_ids: tuple[str, ...]
    orientation: OrientationInference
    n_samples: int
    n_genes: int
    sample_preview: tuple[str, ...]
    gene_preview: tuple[str, ...]
    missingness_fraction: float
    negative_value_count: int


@dataclass(frozen=True, slots=True)
class DatasetValidationResult:
    status: ValidationStatus
    issues: tuple[ValidationIssue, ...]
    orientation: OrientationInference | None
    n_samples: int | None = None
    n_genes: int | None = None
    sample_preview: tuple[str, ...] = ()
    gene_preview: tuple[str, ...] = ()
    content_hash: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "issues": [i.to_dict() for i in self.issues],
            "orientation": self.orientation.to_dict() if self.orientation else None,
            "n_samples": self.n_samples,
            "n_genes": self.n_genes,
            "sample_preview": list(self.sample_preview),
            "gene_preview": list(self.gene_preview),
            "content_hash": self.content_hash,
        }
