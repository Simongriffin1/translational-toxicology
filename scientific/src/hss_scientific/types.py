"""Shared evidence labels and analysis-design enumerations."""

from __future__ import annotations

from enum import StrEnum


class EvidenceKind(StrEnum):
    OBSERVED = "observed"
    GENERATED = "generated"
    INFERRED = "inferred"


class ExpressionMatrixKind(StrEnum):
    RAW_COUNTS = "raw_counts"
    NORMALIZED = "normalized"
    LOG_TRANSFORMED = "log_transformed"


class AnalysisDesign(StrEnum):
    """Hard safeguards against silent observed/generated mixing."""

    OBSERVED_ONLY = "observed_only"
    GENERATED_ONLY = "generated_only"
    SIDE_BY_SIDE = "side_by_side"
    APPROVED_AUGMENTED = "approved_augmented"


AUGMENTED_ANALYSIS_AVAILABLE = False
