"""Bulk RNA-seq artifact and result types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from hss_scientific.types import EvidenceKind, ExpressionMatrixKind


@dataclass(frozen=True, slots=True)
class SampleRecord:
    sample_id: str
    group: str
    evidence_kind: EvidenceKind
    batch: str | None = None


@dataclass(frozen=True, slots=True)
class BulkRnaArtifacts:
    counts: pd.DataFrame
    samples: tuple[SampleRecord, ...]
    matrix_kind: ExpressionMatrixKind = ExpressionMatrixKind.RAW_COUNTS


@dataclass(frozen=True, slots=True)
class PipelineStageRecord:
    stage: str
    status: str = "completed"
    detail: str = ""


@dataclass(frozen=True, slots=True)
class BulkRnaConfig:
    config_version: str = "bulk-de-v1"
    outlier_z_threshold: float = 3.0
    remove_sample_ids: tuple[str, ...] = ()
    treated_group: str = "treated"
    control_group: str = "control"
    fdr_alpha: float = 0.05


@dataclass
class BulkRnaResult:
    de_table: pd.DataFrame
    sample_qc: pd.DataFrame
    library_sizes: pd.DataFrame
    volcano: pd.DataFrame
    effect_sizes: pd.DataFrame
    pca: pd.DataFrame
    stages: list[PipelineStageRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    removed_samples: list[str] = field(default_factory=list)
    evidence_kinds_used: list[str] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)
    config_version: str = "bulk-de-v1"
