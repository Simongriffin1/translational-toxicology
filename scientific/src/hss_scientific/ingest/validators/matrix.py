"""Expression matrix and metadata validators."""

from __future__ import annotations

from collections import Counter
from typing import Any

from hss_scientific.ingest.security import MAX_PREVIEW_ITEMS, FileSecurityLimits
from hss_scientific.ingest.types import (
    DatasetValidationResult,
    MatrixOrientation,
    OrientationInference,
    TabularParseResult,
    ValidationIssue,
    ValidationSeverity,
    ValidationStatus,
)


def _try_float(value: str) -> float | None:
    text = value.strip()
    if text == "" or text.upper() in {"NA", "NAN", "NULL", "."}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def infer_orientation(
    parsed: TabularParseResult,
    *,
    metadata_sample_ids: set[str] | None = None,
) -> OrientationInference:
    """Infer genes-as-rows vs samples-as-rows with an explicit confidence score.

    Never apply silently — return inference for the caller to display.
    """
    header_ids = {h for h in parsed.headers[1:] if h}
    first_col_ids = {row[0].strip() for row in parsed.rows if row and row[0].strip()}
    meta = metadata_sample_ids or set()

    genes_as_rows_score = 0.0
    samples_as_rows_score = 0.0
    rationales: list[str] = []

    # Heuristic 1: metadata sample IDs align with header vs first column.
    if meta:
        header_overlap = len(header_ids & meta) / max(len(meta), 1)
        first_overlap = len(first_col_ids & meta) / max(len(meta), 1)
        if header_overlap > first_overlap:
            genes_as_rows_score += 0.45
            rationales.append(
                f"metadata sample IDs overlap headers ({header_overlap:.2f}) more than first column"
            )
        elif first_overlap > header_overlap:
            samples_as_rows_score += 0.45
            rationales.append(
                f"metadata sample IDs overlap first column ({first_overlap:.2f}) more than headers"
            )
        else:
            rationales.append("metadata sample IDs do not clearly prefer either orientation")

    # Heuristic 2: gene-like IDs tend to appear as the larger unique set on RNA matrices.
    n_header = len(header_ids)
    n_first = len(first_col_ids)
    if n_first > n_header * 1.5:
        genes_as_rows_score += 0.25
        rationales.append("first column has substantially more unique IDs (gene-like)")
    elif n_header > n_first * 1.5:
        samples_as_rows_score += 0.25
        rationales.append("header has substantially more unique IDs (gene-like)")

    # Heuristic 3: first header cell often labels the index ("gene_id", "sample_id").
    index_name = parsed.headers[0].lower() if parsed.headers else ""
    if index_name in {"gene", "gene_id", "geneid", "ensembl_id", "symbol"}:
        genes_as_rows_score += 0.55
        rationales.append(f"index header {parsed.headers[0]!r} suggests genes as rows")
    elif index_name in {"sample", "sample_id", "sampleid", "barcode"}:
        samples_as_rows_score += 0.55
        rationales.append(f"index header {parsed.headers[0]!r} suggests samples as rows")

    if genes_as_rows_score > samples_as_rows_score:
        inferred = MatrixOrientation.GENES_AS_ROWS
        confidence = min(0.95, 0.4 + genes_as_rows_score)
    elif samples_as_rows_score > genes_as_rows_score:
        inferred = MatrixOrientation.SAMPLES_AS_ROWS
        confidence = min(0.95, 0.4 + samples_as_rows_score)
    else:
        inferred = MatrixOrientation.UNKNOWN
        confidence = 0.2
        rationales.append("insufficient signal to choose orientation")

    return OrientationInference(
        inferred=inferred,
        confidence=round(confidence, 3),
        rationale="; ".join(rationales) if rationales else "no heuristics matched",
        applied=False,
    )


def validate_expression_matrix(
    parsed: TabularParseResult,
    *,
    orientation: OrientationInference,
    metadata_sample_ids: set[str] | None = None,
    limits: FileSecurityLimits | None = None,
) -> DatasetValidationResult:
    lim = limits or FileSecurityLimits()
    issues: list[ValidationIssue] = []

    if parsed.n_rows == 0 or parsed.n_cols < 2:
        issues.append(
            ValidationIssue(
                code="implausible_dimensions",
                severity=ValidationSeverity.REJECT,
                message="Expression matrix must have at least one data row and one sample/gene column",
                details={"n_rows": parsed.n_rows, "n_cols": parsed.n_cols},
            )
        )
        return DatasetValidationResult(
            status=ValidationStatus.FAILED,
            issues=tuple(issues),
            orientation=orientation,
        )

    if parsed.n_rows > lim.max_rows or parsed.n_cols > lim.max_cols:
        issues.append(
            ValidationIssue(
                code="oversized_dimensions",
                severity=ValidationSeverity.REJECT,
                message="Matrix dimensions exceed configured limits",
                details={
                    "n_rows": parsed.n_rows,
                    "n_cols": parsed.n_cols,
                    "max_rows": lim.max_rows,
                    "max_cols": lim.max_cols,
                },
            )
        )

    # Resolve IDs according to inferred orientation — but do not transpose silently.
    if orientation.inferred == MatrixOrientation.GENES_AS_ROWS:
        gene_ids = [row[0].strip() for row in parsed.rows]
        sample_ids = [h.strip() for h in parsed.headers[1:]]
    elif orientation.inferred == MatrixOrientation.SAMPLES_AS_ROWS:
        sample_ids = [row[0].strip() for row in parsed.rows]
        gene_ids = [h.strip() for h in parsed.headers[1:]]
    else:
        issues.append(
            ValidationIssue(
                code="orientation_unknown",
                severity=ValidationSeverity.REJECT,
                message=(
                    "Matrix orientation could not be inferred with confidence. "
                    "Confirm genes-as-rows or samples-as-rows before analysis."
                ),
                details=orientation.to_dict(),
            )
        )
        gene_ids = [row[0].strip() for row in parsed.rows]
        sample_ids = [h.strip() for h in parsed.headers[1:]]

    issues.extend(_duplicate_id_issues("gene", gene_ids))
    issues.extend(_duplicate_id_issues("sample", sample_ids))

    header_dups = [h for h, c in Counter(parsed.headers).items() if c > 1 and h]
    if header_dups:
        issues.append(
            ValidationIssue(
                code="duplicated_columns",
                severity=ValidationSeverity.REJECT,
                message="Duplicate column headers detected",
                details={"columns": header_dups[:20]},
            )
        )

    numeric_failures = 0
    missing = 0
    negatives = 0
    total_cells = 0
    for row in parsed.rows:
        for cell in row[1:]:
            total_cells += 1
            value = _try_float(cell)
            if value is None:
                if cell.strip() == "" or cell.strip().upper() in {"NA", "NAN", "NULL", "."}:
                    missing += 1
                else:
                    numeric_failures += 1
            elif value < 0:
                negatives += 1

    if numeric_failures:
        issues.append(
            ValidationIssue(
                code="non_numeric_expression",
                severity=ValidationSeverity.REJECT,
                message="Expression matrix contains non-numeric values",
                details={"non_numeric_cells": numeric_failures},
            )
        )

    missing_frac = (missing / total_cells) if total_cells else 0.0
    if missing_frac > 0.2:
        issues.append(
            ValidationIssue(
                code="high_missingness",
                severity=ValidationSeverity.FLAG,
                message=f"Missingness fraction is high ({missing_frac:.2%})",
                details={"missingness_fraction": missing_frac},
            )
        )
    elif missing > 0:
        issues.append(
            ValidationIssue(
                code="missing_values",
                severity=ValidationSeverity.INFO,
                message="Matrix contains missing values",
                details={"missing_cells": missing, "missingness_fraction": missing_frac},
            )
        )

    if negatives:
        issues.append(
            ValidationIssue(
                code="inappropriate_negatives",
                severity=ValidationSeverity.FLAG,
                message="Negative expression values found (unexpected for raw counts)",
                details={"negative_value_count": negatives},
            )
        )

    if metadata_sample_ids is not None:
        samples_set = {s for s in sample_ids if s}
        missing_in_matrix = sorted(metadata_sample_ids - samples_set)
        missing_in_meta = sorted(samples_set - metadata_sample_ids)
        if missing_in_matrix or missing_in_meta:
            issues.append(
                ValidationIssue(
                    code="metadata_expression_mismatch",
                    severity=ValidationSeverity.REJECT,
                    message="Sample IDs in metadata and expression matrix do not align",
                    details={
                        "in_metadata_not_matrix": missing_in_matrix[:50],
                        "in_matrix_not_metadata": missing_in_meta[:50],
                    },
                )
            )

    issues.append(
        ValidationIssue(
            code="orientation_inference",
            severity=ValidationSeverity.INFO,
            message="Orientation inference (not applied automatically)",
            details=orientation.to_dict(),
        )
    )

    status = _status_from_issues(issues)
    return DatasetValidationResult(
        status=status,
        issues=tuple(issues),
        orientation=orientation,
        n_samples=len(sample_ids),
        n_genes=len(gene_ids),
        sample_preview=tuple(sample_ids[:MAX_PREVIEW_ITEMS]),
        gene_preview=tuple(gene_ids[:MAX_PREVIEW_ITEMS]),
    )


def validate_sample_metadata(parsed: TabularParseResult) -> tuple[set[str], list[ValidationIssue]]:
    issues: list[ValidationIssue] = []
    if not parsed.headers:
        return set(), [
            ValidationIssue(
                code="malformed_csv",
                severity=ValidationSeverity.REJECT,
                message="Sample metadata has no headers",
            )
        ]
    id_col = None
    for candidate in ("sample_id", "sample", "id"):
        for idx, header in enumerate(parsed.headers):
            if header.lower() == candidate:
                id_col = idx
                break
        if id_col is not None:
            break
    if id_col is None:
        id_col = 0
        issues.append(
            ValidationIssue(
                code="sample_id_column_assumed",
                severity=ValidationSeverity.FLAG,
                message=f"Assuming first column {parsed.headers[0]!r} is sample_id",
            )
        )

    sample_ids = [row[id_col].strip() for row in parsed.rows if row]
    issues.extend(_duplicate_id_issues("sample", sample_ids))
    empty = sum(1 for s in sample_ids if not s)
    if empty:
        issues.append(
            ValidationIssue(
                code="empty_sample_id",
                severity=ValidationSeverity.REJECT,
                message="Sample metadata contains empty sample IDs",
                details={"empty_count": empty},
            )
        )
    return {s for s in sample_ids if s}, issues


def _duplicate_id_issues(kind: str, ids: list[str]) -> list[ValidationIssue]:
    counts = Counter(i for i in ids if i)
    dups = sorted(i for i, c in counts.items() if c > 1)
    if not dups:
        return []
    return [
        ValidationIssue(
            code=f"duplicate_{kind}_ids",
            severity=ValidationSeverity.REJECT,
            message=f"Duplicate {kind} IDs found",
            details={"ids": dups[:50]},
        )
    ]


def _status_from_issues(issues: list[ValidationIssue]) -> ValidationStatus:
    if any(i.severity == ValidationSeverity.REJECT for i in issues):
        return ValidationStatus.FAILED
    if any(i.severity == ValidationSeverity.FLAG for i in issues):
        return ValidationStatus.PASSED_WITH_FLAGS
    return ValidationStatus.PASSED


def issues_to_dicts(
    issues: list[ValidationIssue] | tuple[ValidationIssue, ...],
) -> list[dict[str, Any]]:
    return [i.to_dict() for i in issues]
