"""JSON experiment metadata parser."""

from __future__ import annotations

import json
from typing import Any

from hss_scientific.ingest.types import ValidationIssue, ValidationSeverity


def parse_experiment_metadata_json(
    data: bytes,
) -> tuple[dict[str, Any] | None, list[ValidationIssue]]:
    issues: list[ValidationIssue] = []
    if not data.strip():
        return None, [
            ValidationIssue(
                code="empty_file",
                severity=ValidationSeverity.REJECT,
                message="JSON experiment metadata file is empty",
            )
        ]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, [
            ValidationIssue(
                code="corrupted_encoding",
                severity=ValidationSeverity.REJECT,
                message="JSON metadata must be UTF-8",
            )
        ]
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [
            ValidationIssue(
                code="malformed_json",
                severity=ValidationSeverity.REJECT,
                message=f"Invalid JSON: {exc.msg}",
                details={"line": exc.lineno, "column": exc.colno},
            )
        ]
    if not isinstance(payload, dict):
        return None, [
            ValidationIssue(
                code="malformed_json",
                severity=ValidationSeverity.REJECT,
                message="Experiment metadata JSON root must be an object",
            )
        ]
    return payload, issues
