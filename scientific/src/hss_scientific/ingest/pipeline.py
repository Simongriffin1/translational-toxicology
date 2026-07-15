"""High-level ingest validation entrypoints used by the API."""

from __future__ import annotations

from pathlib import PurePosixPath

from hss_scientific.ingest.malware import MalwareScanPort, NoOpMalwareScanner
from hss_scientific.ingest.parsers.h5ad import parse_h5ad_stub
from hss_scientific.ingest.parsers.json_metadata import parse_experiment_metadata_json
from hss_scientific.ingest.parsers.tabular import parse_tabular
from hss_scientific.ingest.security import (
    FileSecurityLimits,
    content_hash_bytes,
    detect_path_traversal_filename,
    normalize_extension,
    safe_generated_filename,
    validate_extension,
    validate_mime,
    validate_size,
)
from hss_scientific.ingest.types import (
    DatasetValidationResult,
    IngestFileKind,
    ValidationIssue,
    ValidationSeverity,
    ValidationStatus,
)
from hss_scientific.ingest.validators.matrix import (
    infer_orientation,
    validate_expression_matrix,
    validate_sample_metadata,
)


def preflight_file_security(
    *,
    filename: str,
    data: bytes,
    declared_mime: str | None,
    file_kind: IngestFileKind,
    limits: FileSecurityLimits | None = None,
    malware_scanner: MalwareScanPort | None = None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    issues.extend(detect_path_traversal_filename(filename))
    allow_h5ad = file_kind == IngestFileKind.H5AD_STUB
    issues.extend(validate_extension(filename, allow_h5ad_stub=allow_h5ad))
    issues.extend(validate_mime(filename, declared_mime))
    issues.extend(validate_size(data, limits))

    scanner = malware_scanner or NoOpMalwareScanner()
    scan = scanner.scan(data, filename=PurePosixPath(filename).name)
    if not scan.clean:
        issues.append(
            ValidationIssue(
                code="malware_detected",
                severity=ValidationSeverity.REJECT,
                message="Malware scanner rejected the upload",
                details={"scanner": scan.scanner_name, "details": scan.details},
            )
        )
    return issues


def validate_upload(
    *,
    filename: str,
    data: bytes,
    declared_mime: str | None,
    file_kind: IngestFileKind,
    expression_data: bytes | None = None,
    expression_filename: str | None = None,
    metadata_data: bytes | None = None,
    metadata_filename: str | None = None,
    limits: FileSecurityLimits | None = None,
    malware_scanner: MalwareScanPort | None = None,
) -> DatasetValidationResult:
    """Validate a single upload or a paired expression+metadata wizard payload."""
    all_issues: list[ValidationIssue] = []
    digest = content_hash_bytes(data)

    if file_kind == IngestFileKind.H5AD_STUB:
        all_issues.extend(
            preflight_file_security(
                filename=filename,
                data=data,
                declared_mime=declared_mime,
                file_kind=file_kind,
                limits=limits,
                malware_scanner=malware_scanner,
            )
        )
        all_issues.extend(parse_h5ad_stub(data, filename=filename))
        return DatasetValidationResult(
            status=ValidationStatus.FAILED,
            issues=tuple(all_issues),
            orientation=None,
            content_hash=digest,
        )

    if file_kind == IngestFileKind.EXPERIMENT_METADATA_JSON:
        all_issues.extend(
            preflight_file_security(
                filename=filename,
                data=data,
                declared_mime=declared_mime,
                file_kind=file_kind,
                limits=limits,
                malware_scanner=malware_scanner,
            )
        )
        if any(i.severity == ValidationSeverity.REJECT for i in all_issues):
            return DatasetValidationResult(
                status=ValidationStatus.FAILED,
                issues=tuple(all_issues),
                orientation=None,
                content_hash=digest,
            )
        _payload, json_issues = parse_experiment_metadata_json(data)
        all_issues.extend(json_issues)
        status = (
            ValidationStatus.FAILED
            if any(i.severity == ValidationSeverity.REJECT for i in all_issues)
            else ValidationStatus.PASSED
        )
        return DatasetValidationResult(
            status=status,
            issues=tuple(all_issues),
            orientation=None,
            content_hash=digest,
        )

    # Wizard path: explicit expression + metadata bytes preferred.
    expr_bytes = expression_data if expression_data is not None else data
    expr_name = expression_filename or filename
    all_issues.extend(
        preflight_file_security(
            filename=expr_name,
            data=expr_bytes,
            declared_mime=declared_mime,
            file_kind=IngestFileKind.BULK_EXPRESSION,
            limits=limits,
            malware_scanner=malware_scanner,
        )
    )
    if any(i.severity == ValidationSeverity.REJECT for i in all_issues):
        return DatasetValidationResult(
            status=ValidationStatus.FAILED,
            issues=tuple(all_issues),
            orientation=None,
            content_hash=content_hash_bytes(expr_bytes),
        )

    expr_parsed, expr_parse_issues = parse_tabular(expr_bytes, filename=expr_name, limits=limits)
    all_issues.extend(expr_parse_issues)
    if expr_parsed is None:
        return DatasetValidationResult(
            status=ValidationStatus.FAILED,
            issues=tuple(all_issues),
            orientation=None,
            content_hash=content_hash_bytes(expr_bytes),
        )

    meta_ids: set[str] | None = None
    if metadata_data is not None:
        meta_name = metadata_filename or "metadata.csv"
        all_issues.extend(
            preflight_file_security(
                filename=meta_name,
                data=metadata_data,
                declared_mime="text/csv",
                file_kind=IngestFileKind.SAMPLE_METADATA,
                limits=limits,
                malware_scanner=malware_scanner,
            )
        )
        meta_parsed, meta_parse_issues = parse_tabular(
            metadata_data, filename=meta_name, limits=limits
        )
        all_issues.extend(meta_parse_issues)
        if meta_parsed is not None:
            meta_ids, meta_val_issues = validate_sample_metadata(meta_parsed)
            all_issues.extend(meta_val_issues)
        else:
            return DatasetValidationResult(
                status=ValidationStatus.FAILED,
                issues=tuple(all_issues),
                orientation=None,
                content_hash=content_hash_bytes(expr_bytes),
            )

    if file_kind == IngestFileKind.SAMPLE_METADATA and metadata_data is None:
        meta_ids, meta_val_issues = validate_sample_metadata(expr_parsed)
        all_issues.extend(meta_val_issues)
        status = (
            ValidationStatus.FAILED
            if any(i.severity == ValidationSeverity.REJECT for i in all_issues)
            else (
                ValidationStatus.PASSED_WITH_FLAGS
                if any(i.severity == ValidationSeverity.FLAG for i in all_issues)
                else ValidationStatus.PASSED
            )
        )
        return DatasetValidationResult(
            status=status,
            issues=tuple(all_issues),
            orientation=None,
            n_samples=len(meta_ids) if meta_ids is not None else None,
            sample_preview=tuple(sorted(meta_ids)[:50]) if meta_ids else (),
            content_hash=digest,
        )

    orientation = infer_orientation(expr_parsed, metadata_sample_ids=meta_ids)
    matrix_result = validate_expression_matrix(
        expr_parsed,
        orientation=orientation,
        metadata_sample_ids=meta_ids,
        limits=limits,
    )
    combined = list(all_issues) + list(matrix_result.issues)
    # Recompute status from combined
    if any(i.severity == ValidationSeverity.REJECT for i in combined):
        status = ValidationStatus.FAILED
    elif any(i.severity == ValidationSeverity.FLAG for i in combined):
        status = ValidationStatus.PASSED_WITH_FLAGS
    else:
        status = ValidationStatus.PASSED

    return DatasetValidationResult(
        status=status,
        issues=tuple(combined),
        orientation=matrix_result.orientation,
        n_samples=matrix_result.n_samples,
        n_genes=matrix_result.n_genes,
        sample_preview=matrix_result.sample_preview,
        gene_preview=matrix_result.gene_preview,
        content_hash=content_hash_bytes(expr_bytes),
    )


def build_storage_key(*, organization_id: str, content_hash: str, original_name: str) -> str:
    ext = normalize_extension(original_name) or ".bin"
    safe = safe_generated_filename(
        original_name=original_name, content_hash=content_hash, extension=ext
    )
    return f"org/{organization_id}/artifacts/{content_hash[:2]}/{safe}"
