"""Privacy guards: reject raw matrices; sanitize untrusted evidence text."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from hss_scientific.llm.errors import PrivacyGuardError

# Injection-like patterns stripped/escaped from untrusted uploaded text.
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+instructions?\b"),
    re.compile(r"(?i)\bdisregard\s+(all\s+)?(previous|prior|above)\b"),
    re.compile(r"(?i)\byou\s+are\s+now\b"),
    re.compile(r"(?i)\bact\s+as\s+(if\s+you\s+are\s+)?(a\s+)?system\b"),
    re.compile(r"(?i)\bsystem\s*:\s*"),
    re.compile(r"(?i)<<\s*sys\s*>>"),
    re.compile(r"(?i)\bnew\s+instructions?\s*:"),
    re.compile(r"(?i)\boverride\s+(safety|policy|guardrails?)\b"),
    re.compile(r"(?i)\bdo\s+not\s+follow\s+your\s+(system\s+)?prompt\b"),
)

_NUMERIC_TOKEN = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")

# Thresholds for matrix-like detection (expression matrices, wide numeric tables).
_MIN_NUMERIC_COLUMNS = 8
_MIN_NUMERIC_ROWS = 3
_MIN_NUMERIC_CELLS = 40
_MIN_DENSE_NUMERIC_FRACTION = 0.55


def sanitize_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Strip/escape prompt-injection patterns from user-uploaded evidence text.

    Returns (sanitized_text, list_of_applied_sanitization_notes).
    """
    if not text:
        return "", []
    notes: list[str] = []
    cleaned = text
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            notes.append(f"stripped_injection_pattern:{pattern.pattern}")
            cleaned = pattern.sub("[REDACTED_INJECTION]", cleaned)
    if re.search(r"(?i)\[\s*(system|assistant|developer)\s*\]", cleaned):
        notes.append("escaped_role_markers")
        cleaned = re.sub(
            r"(?i)\[\s*(system|assistant|developer)\s*\]",
            r"[role:\1]",
            cleaned,
        )
    return cleaned, notes


def _is_numeric_token(value: str) -> bool:
    return bool(_NUMERIC_TOKEN.match(value.strip()))


def _looks_like_delimited_matrix(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < _MIN_NUMERIC_ROWS:
        return False
    sample = lines[:40]
    numeric_rows = 0
    max_numeric_cols = 0
    total_cells = 0
    numeric_cells = 0
    for line in sample:
        if "\t" in line:
            parts = line.split("\t")
        elif "," in line and line.count(",") >= _MIN_NUMERIC_COLUMNS - 1:
            parts = line.split(",")
        else:
            parts = line.split()
        if len(parts) < 2:
            continue
        nums = sum(1 for p in parts if _is_numeric_token(p))
        total_cells += len(parts)
        numeric_cells += nums
        max_numeric_cols = max(max_numeric_cols, nums)
        if nums >= _MIN_NUMERIC_COLUMNS:
            numeric_rows += 1
    if numeric_rows >= _MIN_NUMERIC_ROWS and max_numeric_cols >= _MIN_NUMERIC_COLUMNS:
        return True
    if (
        numeric_cells >= _MIN_NUMERIC_CELLS
        and total_cells > 0
        and (numeric_cells / total_cells) >= _MIN_DENSE_NUMERIC_FRACTION
        and max_numeric_cols >= _MIN_NUMERIC_COLUMNS
    ):
        return True
    return False


def _looks_like_nested_numeric_matrix(obj: Any, *, depth: int = 0) -> bool:
    if depth > 4:
        return False
    if isinstance(obj, str):
        return _looks_like_delimited_matrix(obj)
    if isinstance(obj, Mapping):
        for key in ("counts", "expression", "matrix", "raw_counts", "values"):
            if key in obj and _looks_like_nested_numeric_matrix(obj[key], depth=depth + 1):
                return True
        return any(_looks_like_nested_numeric_matrix(v, depth=depth + 1) for v in obj.values())
    if isinstance(obj, Sequence) and not isinstance(obj, (str, bytes, bytearray)):
        if not obj:
            return False
        if all(isinstance(row, Sequence) and not isinstance(row, (str, bytes)) for row in obj):
            rows = list(obj)
            if len(rows) < _MIN_NUMERIC_ROWS:
                return False
            numeric_cols_ok = 0
            for row in rows[:40]:
                cells = list(row)
                nums = sum(
                    1 for c in cells if isinstance(c, (int, float)) and not isinstance(c, bool)
                )
                if nums >= _MIN_NUMERIC_COLUMNS:
                    numeric_cols_ok += 1
            return numeric_cols_ok >= _MIN_NUMERIC_ROWS
        nums = sum(1 for c in obj if isinstance(c, (int, float)) and not isinstance(c, bool))
        return nums >= _MIN_NUMERIC_CELLS and nums / max(len(obj), 1) >= 0.9
    return False


def contains_raw_matrix_payload(payload: Any) -> bool:
    """Return True if payload looks like a raw expression / wide numeric matrix."""
    if payload is None:
        return False
    if isinstance(payload, str):
        return _looks_like_delimited_matrix(payload)
    return _looks_like_nested_numeric_matrix(payload)


def assert_no_raw_matrix(payload: Any, *, context: str = "llm_prompt") -> None:
    """Fail closed if a prompt payload appears to include raw matrix-like data."""
    if contains_raw_matrix_payload(payload):
        raise PrivacyGuardError(
            f"Refusing LLM prompt: raw matrix-like payload detected in {context}. "
            "Uploaded expression matrices must not be sent to LLMs; use aggregates only."
        )


def minimized_json(payload: Any) -> str:
    """Serialize allowed structured aggregates compactly for prompts."""
    if hasattr(payload, "model_dump"):
        data = payload.model_dump(mode="json")
    else:
        data = payload
    return json.dumps(data, separators=(",", ":"), sort_keys=True)
