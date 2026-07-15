"""Tabular CSV/TSV parsers for bulk expression and sample metadata."""

from __future__ import annotations

import csv
import io
from typing import Literal

from hss_scientific.ingest.security import FileSecurityLimits, looks_like_formula_cell
from hss_scientific.ingest.types import TabularParseResult, ValidationIssue, ValidationSeverity


def detect_delimiter(sample: str) -> Literal[",", "\t"]:
    if sample.count("\t") > sample.count(","):
        return "\t"
    return ","


def decode_bytes(data: bytes) -> tuple[str, str, list[ValidationIssue]]:
    """Decode with utf-8 then latin-1 fallback; never guess silently."""
    issues: list[ValidationIssue] = []
    try:
        return data.decode("utf-8"), "utf-8", issues
    except UnicodeDecodeError:
        issues.append(
            ValidationIssue(
                code="encoding_not_utf8",
                severity=ValidationSeverity.FLAG,
                message="File is not valid UTF-8; attempting latin-1 decode for inspection",
            )
        )
        try:
            return data.decode("latin-1"), "latin-1", issues
        except UnicodeDecodeError as exc:  # pragma: no cover — latin-1 always decodes
            issues.append(
                ValidationIssue(
                    code="corrupted_encoding",
                    severity=ValidationSeverity.REJECT,
                    message="Unable to decode file encoding",
                    details={"error": str(exc)},
                )
            )
            return "", "unknown", issues


def parse_tabular(
    data: bytes,
    *,
    filename: str = "upload.csv",
    limits: FileSecurityLimits | None = None,
) -> tuple[TabularParseResult | None, list[ValidationIssue]]:
    lim = limits or FileSecurityLimits()
    text, encoding, issues = decode_bytes(data)
    if any(i.severity == ValidationSeverity.REJECT for i in issues):
        return None, issues
    if not text.strip():
        issues.append(
            ValidationIssue(
                code="empty_file",
                severity=ValidationSeverity.REJECT,
                message="Tabular file has no content after decode",
            )
        )
        return None, issues

    # Prefer extension hint, else sniff.
    lower = filename.lower()
    if lower.endswith(".tsv"):
        delimiter: Literal[",", "\t"] = "\t"
    elif lower.endswith(".csv"):
        delimiter = ","
    else:
        delimiter = detect_delimiter(text[:4096])

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        headers = next(reader)
    except StopIteration:
        issues.append(
            ValidationIssue(
                code="malformed_csv",
                severity=ValidationSeverity.REJECT,
                message="CSV/TSV has no header row",
            )
        )
        return None, issues

    if not headers or all(h.strip() == "" for h in headers):
        issues.append(
            ValidationIssue(
                code="malformed_csv",
                severity=ValidationSeverity.REJECT,
                message="CSV/TSV header row is empty",
            )
        )
        return None, issues

    rows: list[tuple[str, ...]] = []
    for row_idx, row in enumerate(reader, start=2):
        if len(rows) >= lim.max_rows:
            issues.append(
                ValidationIssue(
                    code="too_many_rows",
                    severity=ValidationSeverity.REJECT,
                    message=f"Row count exceeds limit of {lim.max_rows}",
                    details={"max_rows": lim.max_rows},
                )
            )
            return None, issues
        if len(row) != len(headers):
            issues.append(
                ValidationIssue(
                    code="malformed_csv",
                    severity=ValidationSeverity.REJECT,
                    message=f"Row {row_idx} has {len(row)} columns; expected {len(headers)}",
                    details={
                        "row": row_idx,
                        "expected_cols": len(headers),
                        "actual_cols": len(row),
                    },
                )
            )
            return None, issues
        rows.append(tuple(row))

    if len(headers) > lim.max_cols:
        issues.append(
            ValidationIssue(
                code="too_many_columns",
                severity=ValidationSeverity.REJECT,
                message=f"Column count exceeds limit of {lim.max_cols}",
                details={"n_cols": len(headers), "max_cols": lim.max_cols},
            )
        )
        return None, issues

    # Flag formula-like cells in source (export path sanitizes separately).
    formula_hits = 0
    for sample_row in rows[:100]:
        for cell in sample_row:
            if looks_like_formula_cell(cell):
                formula_hits += 1
    if formula_hits:
        issues.append(
            ValidationIssue(
                code="formula_like_values",
                severity=ValidationSeverity.FLAG,
                message="Cells look like spreadsheet formulas; exports will sanitize them",
                details={"sample_hits": formula_hits},
            )
        )

    result = TabularParseResult(
        headers=tuple(h.strip() for h in headers),
        rows=tuple(rows),
        delimiter=delimiter,
        encoding=encoding,
        n_rows=len(rows),
        n_cols=len(headers),
    )
    return result, issues
