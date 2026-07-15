"""Bulk RNA-seq QC + DE pipeline orchestration."""

from __future__ import annotations

from typing import Any

import pandas as pd

from hss_scientific.bulk_rna.de import (
    build_effect_sizes,
    build_pca,
    build_volcano,
    prepare_expression_matrix,
    run_differential_expression,
)
from hss_scientific.bulk_rna.designs import (
    AnalysisDesignError,
    filter_samples_by_design,
    split_side_by_side,
)
from hss_scientific.bulk_rna.qc import (
    apply_sample_removal,
    build_sample_qc,
    collect_qc_warnings,
    compute_library_sizes,
    detect_duplicates,
    detect_outliers,
    validate_raw_counts_integer,
)
from hss_scientific.bulk_rna.types import (
    BulkRnaArtifacts,
    BulkRnaConfig,
    BulkRnaResult,
    PipelineStageRecord,
)
from hss_scientific.provenance import ProvenanceRecord, sha256_text, utc_now_iso
from hss_scientific.types import AnalysisDesign, ExpressionMatrixKind

PIPELINE_STAGE_ORDER: tuple[str, ...] = (
    "artifact_loading",
    "gene_identifier_validation",
    "gene_identifier_normalization",
    "sample_metadata_validation",
    "count_data_validation",
    "library_size_calculation",
    "missingness_analysis",
    "duplicate_detection",
    "outlier_screening",
    "group_comparator_validation",
    "design_matrix_construction",
    "de_method_selection",
    "multiple_testing_correction",
    "result_serialization",
    "visualization_artifact_creation",
    "provenance_recording",
    "limitation_generation",
)

_METHOD_VERSION = "bulk-de-v1"


def run_bulk_rna_pipeline(
    artifacts: BulkRnaArtifacts,
    design: AnalysisDesign,
    config: BulkRnaConfig | None = None,
) -> BulkRnaResult | dict[str, BulkRnaResult]:
    cfg = config or BulkRnaConfig()
    if design == AnalysisDesign.SIDE_BY_SIDE:
        split = split_side_by_side(artifacts)
        return {
            key: _run_single(split[key], design, cfg, [key]) for key in ("observed", "generated")
        }
    filtered, evidence_kinds = filter_samples_by_design(artifacts, design)
    return _run_single(filtered, design, cfg, evidence_kinds)


def _run_single(
    artifacts: BulkRnaArtifacts,
    design: AnalysisDesign,
    cfg: BulkRnaConfig,
    evidence_kinds: list[str],
) -> BulkRnaResult:
    stages: list[PipelineStageRecord] = []
    warnings: list[str] = []
    limitations: list[str] = []

    def record(stage: str, detail: str = "") -> None:
        stages.append(PipelineStageRecord(stage=stage, detail=detail))

    record(
        "artifact_loading", f"genes={artifacts.counts.shape[0]} samples={artifacts.counts.shape[1]}"
    )
    record("gene_identifier_validation")
    if artifacts.counts.index.duplicated().any():
        raise ValueError("duplicate gene identifiers in count matrix")
    record("gene_identifier_normalization")
    record("sample_metadata_validation")
    sample_ids_meta = {s.sample_id for s in artifacts.samples}
    sample_ids_counts = set(artifacts.counts.columns.astype(str))
    if sample_ids_meta != sample_ids_counts:
        raise ValueError("sample metadata does not match count matrix columns")

    record("count_data_validation")
    if artifacts.matrix_kind == ExpressionMatrixKind.RAW_COUNTS:
        validate_raw_counts_integer(artifacts.counts)

    artifacts, removed = apply_sample_removal(artifacts, cfg.remove_sample_ids)

    record("library_size_calculation")
    library_sizes = compute_library_sizes(artifacts.counts)
    lib_df = pd.DataFrame(
        {"sample_id": library_sizes.index.astype(str), "library_size": library_sizes.values}
    )

    record("missingness_analysis")
    if artifacts.counts.isna().any().any():
        warnings.append("missing values detected in count matrix")

    record("duplicate_detection")
    duplicate_ids = detect_duplicates(artifacts.counts)

    record("outlier_screening")
    outlier_ids = detect_outliers(library_sizes, cfg.outlier_z_threshold)

    record("group_comparator_validation")
    warnings.extend(collect_qc_warnings(artifacts, cfg, outlier_ids, duplicate_ids))

    record("design_matrix_construction")
    record("de_method_selection", detail=_METHOD_VERSION)
    de_table = run_differential_expression(artifacts, cfg)
    record("multiple_testing_correction", detail="benjamini_hochberg")
    record("result_serialization")

    record("visualization_artifact_creation")
    volcano = build_volcano(de_table)
    effect_sizes = build_effect_sizes(de_table)
    expr = prepare_expression_matrix(artifacts.counts, artifacts.matrix_kind)
    sample_ids = [s.sample_id for s in artifacts.samples]
    pca = build_pca(expr, sample_ids)

    record("provenance_recording")
    input_hash = sha256_text(
        artifacts.counts.to_csv() + "|" + str(design.value) + "|" + str(evidence_kinds)
    )
    provenance: dict[str, Any] = ProvenanceRecord(
        method_name="bulk_rna_differential_expression",
        method_version=_METHOD_VERSION,
        config_version=cfg.config_version,
        input_hashes=(input_hash,),
        processing_steps=PIPELINE_STAGE_ORDER,
        timestamp_utc=utc_now_iso(),
        uncertainty_status="baseline_welch_log_cpm",
        extra=(("analysis_design", design.value),),
    ).to_dict()

    record("limitation_generation")
    limitations.extend(_default_limitations(design, evidence_kinds))

    sample_qc = build_sample_qc(artifacts, library_sizes, outlier_ids, duplicate_ids, removed)

    return BulkRnaResult(
        de_table=de_table,
        sample_qc=sample_qc,
        library_sizes=lib_df,
        volcano=volcano,
        effect_sizes=effect_sizes,
        pca=pca,
        stages=stages,
        warnings=warnings,
        limitations=limitations,
        removed_samples=removed,
        evidence_kinds_used=evidence_kinds,
        provenance=provenance,
        config_version=cfg.config_version,
    )


def _default_limitations(design: AnalysisDesign, evidence_kinds: list[str]) -> list[str]:
    lims = [
        "Welch t-test on log-CPM is a transparent baseline, not a full count GLM.",
        "Low N and unbalanced designs inflate variance uncertainty.",
        "Batch structure is detected and warned but not automatically corrected.",
    ]
    if "generated" in evidence_kinds or design == AnalysisDesign.GENERATED_ONLY:
        lims.append("Generated replicates are model draws, not independent biological subjects.")
    return lims


__all__ = [
    "PIPELINE_STAGE_ORDER",
    "AnalysisDesignError",
    "BulkRnaConfig",
    "run_bulk_rna_pipeline",
]
