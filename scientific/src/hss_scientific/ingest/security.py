"""File security helpers for ingest: names, paths, MIME, hashing, CSV export."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from hss_scientific.ingest.types import ValidationIssue, ValidationSeverity

# MVP limits — intentionally small for fixture-scale uploads.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MiB
MAX_ROWS = 5_000
MAX_COLS = 2_000
MAX_PREVIEW_ITEMS = 50

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".csv", ".tsv", ".txt", ".json"})
# Future interface only — accepted for naming checks when kind=h5ad_stub, not parsed.
H5AD_EXTENSIONS: frozenset[str] = frozenset({".h5ad"})

ALLOWED_MIME_BY_EXTENSION: dict[str, frozenset[str]] = {
    ".csv": frozenset({"text/csv", "text/plain", "application/csv", "application/octet-stream"}),
    ".tsv": frozenset({"text/tab-separated-values", "text/plain", "application/octet-stream"}),
    ".txt": frozenset({"text/plain", "application/octet-stream"}),
    ".json": frozenset({"application/json", "text/json", "text/plain", "application/octet-stream"}),
    ".h5ad": frozenset({"application/octet-stream", "application/x-hdf5"}),
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t=", "\r=")


@dataclass(frozen=True, slots=True)
class FileSecurityLimits:
    max_bytes: int = MAX_UPLOAD_BYTES
    max_rows: int = MAX_ROWS
    max_cols: int = MAX_COLS


def content_hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_extension(filename: str) -> str:
    return PurePosixPath(filename).suffix.lower()


def assert_safe_relative_key(storage_key: str) -> None:
    """Reject path traversal and absolute keys for object-storage keys."""
    if not storage_key or storage_key.startswith("/") or storage_key.startswith("\\"):
        raise ValueError("storage key must be a non-empty relative path")
    parts = PurePosixPath(storage_key).parts
    if any(part in {".", ".."} for part in parts):
        raise ValueError("storage key must not contain path traversal segments")
    if "\\" in storage_key:
        raise ValueError("storage key must use forward-slash separators only")


def safe_generated_filename(*, original_name: str, content_hash: str, extension: str) -> str:
    """Content-addressed safe name — original basename never used as a path segment."""
    stem = PurePosixPath(original_name).stem
    cleaned = _SAFE_NAME_RE.sub("_", stem).strip("._")[:64] or "upload"
    ext = extension if extension.startswith(".") else f".{extension}"
    return f"{content_hash[:16]}_{cleaned}{ext}"


def validate_extension(
    filename: str,
    *,
    allow_h5ad_stub: bool = False,
) -> list[ValidationIssue]:
    ext = normalize_extension(filename)
    allowed = set(ALLOWED_EXTENSIONS)
    if allow_h5ad_stub:
        allowed |= set(H5AD_EXTENSIONS)
    if ext not in allowed:
        return [
            ValidationIssue(
                code="invalid_extension",
                severity=ValidationSeverity.REJECT,
                message=f"Extension {ext!r} is not allowed",
                details={"filename": PurePosixPath(filename).name, "extension": ext},
            )
        ]
    return []


def validate_mime(filename: str, declared_mime: str | None) -> list[ValidationIssue]:
    ext = normalize_extension(filename)
    if declared_mime is None or declared_mime.strip() == "":
        return [
            ValidationIssue(
                code="missing_mime",
                severity=ValidationSeverity.FLAG,
                message="MIME type was not provided; content will still be size/encoding checked",
                details={},
            )
        ]
    allowed = ALLOWED_MIME_BY_EXTENSION.get(ext, frozenset())
    mime = declared_mime.split(";")[0].strip().lower()
    if mime not in allowed:
        return [
            ValidationIssue(
                code="mime_mismatch",
                severity=ValidationSeverity.REJECT,
                message=f"MIME type {mime!r} is not valid for extension {ext}",
                details={"declared_mime": mime, "extension": ext},
            )
        ]
    return []


def validate_size(data: bytes, limits: FileSecurityLimits | None = None) -> list[ValidationIssue]:
    lim = limits or FileSecurityLimits()
    if len(data) == 0:
        return [
            ValidationIssue(
                code="empty_file",
                severity=ValidationSeverity.REJECT,
                message="Uploaded file is empty",
            )
        ]
    if len(data) > lim.max_bytes:
        return [
            ValidationIssue(
                code="file_too_large",
                severity=ValidationSeverity.REJECT,
                message=f"File exceeds max size of {lim.max_bytes} bytes",
                details={"size_bytes": len(data), "max_bytes": lim.max_bytes},
            )
        ]
    return []


def detect_path_traversal_filename(filename: str) -> list[ValidationIssue]:
    name = filename.replace("\\", "/")
    if ".." in PurePosixPath(name).parts or name.startswith("/") or ":" in PurePosixPath(name).name:
        return [
            ValidationIssue(
                code="path_traversal",
                severity=ValidationSeverity.REJECT,
                message="Filename contains path traversal or absolute path components",
                details={"filename": PurePosixPath(filename).name},
            )
        ]
    # Even if OS would strip directories, reject when the client sends nested paths.
    if "/" in name:
        return [
            ValidationIssue(
                code="path_traversal",
                severity=ValidationSeverity.REJECT,
                message="Filename must not include directory separators",
                details={"filename": PurePosixPath(filename).name},
            )
        ]
    return []


def looks_like_formula_cell(value: str) -> bool:
    stripped = value.lstrip()
    return any(stripped.startswith(prefix) for prefix in ("=", "+", "-", "@"))


def sanitize_csv_export_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection for exported CSV cells."""
    text = "" if value is None else str(value)
    if text and looks_like_formula_cell(text):
        return f"'{text}"
    return text


def sanitize_csv_export_row(values: list[object]) -> list[str]:
    return [sanitize_csv_export_cell(v) for v in values]
