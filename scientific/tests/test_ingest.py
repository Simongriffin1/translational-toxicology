"""Unit tests for ingest security, parsers, validators, and adversarial fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from hss_scientific.ingest.malware import NoOpMalwareScanner
from hss_scientific.ingest.pipeline import build_storage_key, validate_upload
from hss_scientific.ingest.retention import DefaultRetentionPolicy
from hss_scientific.ingest.security import (
    FileSecurityLimits,
    assert_safe_relative_key,
    content_hash_bytes,
    detect_path_traversal_filename,
    sanitize_csv_export_cell,
    sanitize_csv_export_row,
    validate_mime,
)
from hss_scientific.ingest.storage import LocalFilesystemStorage, S3CompatibleStorage
from hss_scientific.ingest.types import IngestFileKind, ValidationSeverity, ValidationStatus

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "adversarial"
# Cross-repo mirror for shared adversarial corpus
ROOT_FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "adversarial"


def _codes(result: object) -> set[str]:
    assert hasattr(result, "issues")
    return {i.code for i in result.issues}  # type: ignore[attr-defined]


def test_path_traversal_filename_rejected() -> None:
    issues = detect_path_traversal_filename("../../etc/passwd.csv")
    assert any(i.code == "path_traversal" for i in issues)
    with pytest.raises(ValueError):
        assert_safe_relative_key("../escape")
    with pytest.raises(ValueError):
        assert_safe_relative_key("/absolute/key")


def test_fake_mime_rejected() -> None:
    issues = validate_mime("data.csv", "application/x-msdownload")
    assert any(i.code == "mime_mismatch" for i in issues)


def test_malformed_csv_fixture() -> None:
    data = (FIXTURES / "malformed.csv").read_bytes()
    result = validate_upload(
        filename="malformed.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert result.status == ValidationStatus.FAILED
    assert "malformed_csv" in _codes(result)


def test_duplicate_sample_ids() -> None:
    data = (FIXTURES / "duplicate_sample_ids.csv").read_bytes()
    result = validate_upload(
        filename="duplicate_sample_ids.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.SAMPLE_METADATA,
    )
    assert result.status == ValidationStatus.FAILED
    assert "duplicate_sample_ids" in _codes(result)


def test_mismatched_metadata() -> None:
    expr = (FIXTURES / "valid_expression.csv").read_bytes()
    meta = (FIXTURES / "mismatched_metadata.csv").read_bytes()
    result = validate_upload(
        filename="valid_expression.csv",
        data=expr,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
        expression_data=expr,
        metadata_data=meta,
        metadata_filename="mismatched_metadata.csv",
    )
    assert result.status == ValidationStatus.FAILED
    assert "metadata_expression_mismatch" in _codes(result)


def test_formula_injection_flagged_and_export_sanitized() -> None:
    data = (FIXTURES / "formula_injection.csv").read_bytes()
    result = validate_upload(
        filename="formula_injection.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert "formula_like_values" in _codes(result)
    assert sanitize_csv_export_cell("=1+1").startswith("'")
    assert sanitize_csv_export_row(["@SUM(A1)", "ok"])[0].startswith("'")


def test_oversized_dimensions_with_tight_limits() -> None:
    data = (FIXTURES / "oversized_wide.csv").read_bytes()
    result = validate_upload(
        filename="oversized_wide.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
        limits=FileSecurityLimits(max_bytes=1024 * 1024, max_rows=100, max_cols=10),
    )
    assert result.status == ValidationStatus.FAILED
    assert "too_many_columns" in _codes(result) or "oversized_dimensions" in _codes(result)


def test_corrupted_encoding() -> None:
    data = (FIXTURES / "corrupted_encoding.csv").read_bytes()
    result = validate_upload(
        filename="corrupted_encoding.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    # latin-1 fallback may parse, but UTF-8 failure is flagged
    assert "encoding_not_utf8" in _codes(result) or "corrupted_encoding" in _codes(result)


def test_negative_counts_flagged() -> None:
    data = (FIXTURES / "negative_counts.csv").read_bytes()
    result = validate_upload(
        filename="negative_counts.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert "inappropriate_negatives" in _codes(result)


def test_empty_file_rejected() -> None:
    data = (FIXTURES / "empty.csv").read_bytes()
    result = validate_upload(
        filename="empty.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert result.status == ValidationStatus.FAILED
    assert "empty_file" in _codes(result)


def test_valid_expression_with_metadata_and_orientation() -> None:
    expr = (FIXTURES / "valid_expression.csv").read_bytes()
    meta = (FIXTURES / "valid_metadata.csv").read_bytes()
    result = validate_upload(
        filename="valid_expression.csv",
        data=expr,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
        expression_data=expr,
        metadata_data=meta,
        metadata_filename="valid_metadata.csv",
    )
    assert result.status in {ValidationStatus.PASSED, ValidationStatus.PASSED_WITH_FLAGS}
    assert result.orientation is not None
    assert result.orientation.applied is False
    assert result.orientation.confidence > 0
    assert result.n_samples == 3
    assert result.n_genes == 3
    assert "orientation_inference" in _codes(result)


def test_duplicate_genes() -> None:
    data = (FIXTURES / "duplicate_genes.csv").read_bytes()
    result = validate_upload(
        filename="duplicate_genes.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert result.status == ValidationStatus.FAILED
    assert "duplicate_gene_ids" in _codes(result)


def test_h5ad_stub_rejects_parse() -> None:
    result = validate_upload(
        filename="future.h5ad",
        data=b"not-a-real-h5ad",
        declared_mime="application/octet-stream",
        file_kind=IngestFileKind.H5AD_STUB,
    )
    assert result.status == ValidationStatus.FAILED
    assert "h5ad_not_implemented" in _codes(result)


def test_json_experiment_metadata() -> None:
    data = (FIXTURES / "experiment_metadata.json").read_bytes()
    result = validate_upload(
        filename="experiment_metadata.json",
        data=data,
        declared_mime="application/json",
        file_kind=IngestFileKind.EXPERIMENT_METADATA_JSON,
    )
    assert result.status == ValidationStatus.PASSED


def test_local_filesystem_immutable_and_hash() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        store = LocalFilesystemStorage(tmp)
        payload = b"abc"
        digest = content_hash_bytes(payload)
        key = build_storage_key(
            organization_id="org1", content_hash=digest, original_name="expr.csv"
        )
        stored = store.put_bytes(key, payload, content_type="text/csv")
        assert stored.content_hash == digest
        with pytest.raises(FileExistsError):
            store.put_bytes(key, payload)
        store.soft_delete(key)
        assert store.exists(key) is False


def test_s3_stub_raises() -> None:
    s3 = S3CompatibleStorage(bucket="hss-artifacts")
    with pytest.raises(NotImplementedError):
        s3.put_bytes("org/a/b", b"x")


def test_retention_policy_immutable() -> None:
    from datetime import UTC, datetime

    policy = DefaultRetentionPolicy(soft_delete_grace_days=30)
    decision = policy.evaluate(
        created_at=datetime.now(UTC),
        immutable=True,
        soft_deleted=False,
    )
    assert decision.may_delete is False


def test_malware_noop_clean() -> None:
    scan = NoOpMalwareScanner().scan(b"x", filename="a.csv")
    assert scan.clean is True


def test_root_adversarial_fixtures_mirror_exists() -> None:
    assert (ROOT_FIXTURES / "empty.csv").exists()
    assert (ROOT_FIXTURES / "path_traversal_payload.csv").exists()


def test_reject_severity_blocks_status() -> None:
    data = (FIXTURES / "empty.csv").read_bytes()
    result = validate_upload(
        filename="empty.csv",
        data=data,
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    assert any(i.severity == ValidationSeverity.REJECT for i in result.issues)
