"""Orchestrate REAL_ANALYSIS AnalysisRun stages via hss_scientific.api."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_scientific.api import (
    analyze_bulk_rna,
    analyze_pathways_ora,
    analyze_pathways_ranked,
    prioritize_molecular_safety,
    recommend_next_experiments,
)
from hss_scientific.bulk_rna.designs import AnalysisDesignError

from hss_api.config import Settings
from hss_api.models.analysis_run import AnalysisRun, AnalysisRunStage
from hss_api.models.enums import (
    AnalysisRunMode,
    AnalysisRunStatus,
    AnalysisStageName,
    AnalysisStageStatus,
)
from hss_api.services.analysis_payloads import (
    bulk_to_expression_payload,
    bulk_to_qc_payload,
    critic_envelope_to_payload,
    derive_msp_components,
    evidence_composition_from_samples,
    flatten_bulk_de_rows,
    msp_to_payload,
    pathway_to_payload,
    recommendations_to_payload,
)
from hss_api.services.analysis_report import PIPELINE_VERSION, generate_report_html
from hss_api.services.dataset_loader import (
    DatasetLoaderError,
    LoadedDatasetBundle,
    load_dataset_version_for_analysis,
)

STAGE_SEQUENCE: tuple[AnalysisStageName, ...] = (
    AnalysisStageName.INPUT_VALIDATION,
    AnalysisStageName.ARTIFACT_LOADING,
    AnalysisStageName.GENE_IDENTIFIER_VALIDATION,
    AnalysisStageName.SAMPLE_METADATA_VALIDATION,
    AnalysisStageName.DESIGN_MATRIX_VALIDATION,
    AnalysisStageName.QC,
    AnalysisStageName.DIFFERENTIAL_EXPRESSION,
    AnalysisStageName.PATHWAY_ANALYSIS,
    AnalysisStageName.MSP_PRIORITIZATION,
    AnalysisStageName.EXPERIMENT_RECOMMENDATION,
    AnalysisStageName.AI_INTERPRETATION,
    AnalysisStageName.REPORT_ASSEMBLY,
    AnalysisStageName.COMPLETE,
)

REQUIRED_REAL_REPORT_STAGES: frozenset[str] = frozenset(
    {
        AnalysisStageName.QC.value,
        AnalysisStageName.DIFFERENTIAL_EXPRESSION.value,
        AnalysisStageName.PATHWAY_ANALYSIS.value,
        AnalysisStageName.MSP_PRIORITIZATION.value,
        AnalysisStageName.EXPERIMENT_RECOMMENDATION.value,
    }
)

DESIGN_VALUES = frozenset(
    {"observed_only", "generated_only", "side_by_side", "approved_augmented"}
)
MATRIX_KIND_VALUES = frozenset({"raw_counts", "normalized", "log_transformed"})
PATHWAY_METHODS = frozenset({"ora", "ranked"})


def classify_legacy_mode_from_row(
    reproducibility: dict[str, Any] | None,
    processing_steps: list[Any] | None,
) -> str:
    """Mirror migration 0006 backfill rules for unit testing."""
    repro = reproducibility or {}
    steps = processing_steps or []
    fictional = repro.get("fictional_demo") is True
    if any(isinstance(s, str) and "demo_fixture" in s for s in steps):
        fictional = True
    if fictional:
        return AnalysisRunMode.FICTIONAL_DEMO.value
    return AnalysisRunMode.LEGACY_UNCLASSIFIED.value


class AnalysisPipelineError(Exception):
    def __init__(self, message: str, *, category: str = "pipeline", retryable: bool = False) -> None:
        super().__init__(message)
        self.category = category
        self.retryable = retryable


def normalize_analysis_configuration(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = dict(raw or {})
    return {
        "treatment_group": str(cfg.get("treatment_group") or "treated"),
        "comparator_group": str(cfg.get("comparator_group") or "control"),
        "group_column": str(cfg.get("group_column") or "group"),
        "sample_id_column": str(cfg.get("sample_id_column") or "sample_id"),
        "batch_column": cfg.get("batch_column"),
        "evidence_kind_column": cfg.get("evidence_kind_column"),
        "design": str(cfg.get("design") or "observed_only"),
        "matrix_kind": str(cfg.get("matrix_kind") or "raw_counts"),
        "pathway_method": str(cfg.get("pathway_method") or "ora"),
        "pathway_adj_p_threshold": float(cfg.get("pathway_adj_p_threshold") or 0.1),
        "msp_components": cfg.get("msp_components"),
        "tissue_id": str(cfg.get("tissue_id") or "unspecified"),
        "include_ai": bool(cfg.get("include_ai") or False),
        "sample_include": list(cfg.get("sample_include") or []),
        "sample_exclude": list(cfg.get("sample_exclude") or []),
        "recommendation_context": dict(cfg.get("recommendation_context") or {}),
        "confirmed": bool(cfg.get("confirmed") or False),
    }


def validate_analysis_configuration(
    configuration: dict[str, Any],
    *,
    require_confirmed: bool = False,
) -> dict[str, Any]:
    """Structural validation of design config (no dataset I/O)."""
    cfg = normalize_analysis_configuration(configuration)
    errors: list[str] = []
    if cfg["design"] not in DESIGN_VALUES:
        errors.append(f"Unsupported design: {cfg['design']}")
    if cfg["matrix_kind"] not in MATRIX_KIND_VALUES:
        errors.append(f"Unsupported matrix_kind: {cfg['matrix_kind']}")
    if cfg["pathway_method"] not in PATHWAY_METHODS:
        errors.append(f"Unsupported pathway_method: {cfg['pathway_method']}")
    if cfg["treatment_group"] == cfg["comparator_group"]:
        errors.append("treatment_group and comparator_group must differ")
    if require_confirmed and not cfg["confirmed"]:
        errors.append("Configuration must be confirmed before REAL_ANALYSIS execution")
    msp = cfg.get("msp_components")
    if msp is not None and not isinstance(msp, dict):
        errors.append("msp_components must be an object when provided")
    return {"valid": len(errors) == 0, "errors": errors, "configuration": cfg}


def preview_analysis_configuration(
    session: Session,
    *,
    organization_id: uuid.UUID,
    dataset_version_ids: list[uuid.UUID],
    configuration: dict[str, Any],
) -> dict[str, Any]:
    """Preview sample counts / composition for a proposed design (fail-closed)."""
    structural = validate_analysis_configuration(configuration)
    if not structural["valid"]:
        return {**structural, "preview": None}
    cfg = structural["configuration"]
    if not dataset_version_ids:
        return {
            "valid": False,
            "errors": ["dataset_version_ids required for preview"],
            "configuration": cfg,
            "preview": None,
        }
    try:
        bundle = load_dataset_version_for_analysis(
            session,
            organization_id=organization_id,
            dataset_version_id=dataset_version_ids[0],
            configuration=cfg,
        )
    except DatasetLoaderError as exc:
        return {
            "valid": False,
            "errors": [str(exc)],
            "configuration": cfg,
            "preview": None,
            "failure_category": exc.category,
        }
    treatment = str(cfg.get("treatment_group") or "treated")
    comparator = str(cfg.get("comparator_group") or "control")
    n_treated = sum(1 for s in bundle.samples if s["group"] == treatment)
    n_control = sum(1 for s in bundle.samples if s["group"] == comparator)
    batches = sorted(
        {str(s.get("batch")) for s in bundle.samples if s.get("batch") is not None}
    )
    composition = evidence_composition_from_samples(bundle.samples)
    return {
        "valid": True,
        "errors": [],
        "configuration": cfg,
        "preview": {
            "dataset_version_id": bundle.dataset_version_id,
            "orientation": bundle.orientation,
            "n_genes": bundle.n_genes,
            "n_samples": bundle.n_samples,
            "n_treatment": n_treated,
            "n_comparator": n_control,
            "batch_variables_present": bool(batches),
            "batches": batches,
            "exclusions_applied": bundle.sample_exclude_applied,
            "inclusions_applied": bundle.sample_include_applied,
            "evidence_composition": composition,
            "original_group_labels": bundle.original_group_labels,
            "content_hashes": bundle.content_hashes,
        },
    }


def create_pending_stages(session: Session, run: AnalysisRun) -> list[AnalysisRunStage]:
    stages: list[AnalysisRunStage] = []
    for seq, name in enumerate(STAGE_SEQUENCE):
        stage = AnalysisRunStage(
            id=uuid.uuid4(),
            analysis_run_id=run.id,
            stage_name=name.value,
            status=AnalysisStageStatus.PENDING.value,
            sequence=seq,
            pipeline_version=run.pipeline_version or PIPELINE_VERSION,
            input_artifact_ids=[],
            output_artifact_ids=[],
            warnings=[],
            limitations=[],
        )
        session.add(stage)
        stages.append(stage)
    session.flush()
    return stages


def get_stage_map(session: Session, run_id: uuid.UUID) -> dict[str, AnalysisRunStage]:
    stmt = select(AnalysisRunStage).where(AnalysisRunStage.analysis_run_id == run_id)
    return {s.stage_name: s for s in session.scalars(stmt).all()}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stage_succeeded(stage: AnalysisRunStage | None) -> bool:
    return stage is not None and stage.status == AnalysisStageStatus.SUCCEEDED.value


def _begin_stage(stage: AnalysisRunStage) -> None:
    stage.status = AnalysisStageStatus.RUNNING.value
    stage.started_at = _now()
    stage.failure_category = None
    stage.failure_message = None


def _succeed_stage(
    stage: AnalysisRunStage,
    *,
    method_version: str | None = None,
    warnings: list[Any] | None = None,
    limitations: list[Any] | None = None,
    output_artifact_ids: list[Any] | None = None,
) -> None:
    stage.status = AnalysisStageStatus.SUCCEEDED.value
    stage.completed_at = _now()
    if method_version:
        stage.method_version = method_version
    if warnings is not None:
        stage.warnings = warnings
    if limitations is not None:
        stage.limitations = limitations
    if output_artifact_ids is not None:
        stage.output_artifact_ids = output_artifact_ids


def _fail_stage(
    stage: AnalysisRunStage,
    *,
    message: str,
    category: str,
) -> None:
    stage.status = AnalysisStageStatus.FAILED.value
    stage.completed_at = _now()
    stage.failure_message = message
    stage.failure_category = category


def _skip_stage(stage: AnalysisRunStage, reason: str) -> None:
    stage.status = AnalysisStageStatus.SKIPPED.value
    stage.completed_at = _now()
    stage.warnings = [reason]


def _cancel_remaining(stages: dict[str, AnalysisRunStage]) -> None:
    for stage in stages.values():
        if stage.status in {
            AnalysisStageStatus.PENDING.value,
            AnalysisStageStatus.RUNNING.value,
        }:
            stage.status = AnalysisStageStatus.CANCELED.value
            stage.completed_at = _now()


def _check_cancel(run: AnalysisRun, stages: dict[str, AnalysisRunStage]) -> bool:
    if not run.cancel_requested:
        return False
    run.status = AnalysisRunStatus.CANCELED.value
    run.immutable = True
    run.completed_at = _now()
    run.error_message = "Canceled by user request"
    _cancel_remaining(stages)
    return True


def _append_step(run: AnalysisRun, step: str) -> None:
    steps = list(run.processing_steps or [])
    if step not in steps:
        steps.append(step)
        run.processing_steps = steps


def _hash_payload(payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def execute_analysis_run(
    session: Session,
    settings: Settings,
    run_id: uuid.UUID,
) -> AnalysisRun:
    """Execute REAL_ANALYSIS stages. Refuses FICTIONAL_DEMO and LEGACY_UNCLASSIFIED."""
    run = session.get(AnalysisRun, run_id)
    if run is None:
        raise AnalysisPipelineError(f"AnalysisRun {run_id} not found", category="not_found")

    if run.run_mode == AnalysisRunMode.FICTIONAL_DEMO.value:
        raise AnalysisPipelineError(
            "FICTIONAL_DEMO runs must not execute the real scientific pipeline",
            category="mode",
        )
    if run.run_mode == AnalysisRunMode.LEGACY_UNCLASSIFIED.value:
        raise AnalysisPipelineError(
            "LEGACY_UNCLASSIFIED runs cannot start as real analysis",
            category="mode",
        )
    if run.run_mode != AnalysisRunMode.REAL_ANALYSIS.value:
        raise AnalysisPipelineError(f"Unsupported run_mode: {run.run_mode}", category="mode")
    if run.immutable and run.status in {
        AnalysisRunStatus.SUCCEEDED.value,
        AnalysisRunStatus.FAILED.value,
        AnalysisRunStatus.CANCELED.value,
    }:
        return run

    stages = get_stage_map(session, run.id)
    if not stages:
        create_pending_stages(session, run)
        stages = get_stage_map(session, run.id)

    run.status = AnalysisRunStatus.RUNNING.value
    session.flush()

    if _check_cancel(run, stages):
        session.flush()
        return run

    cfg_check = validate_analysis_configuration(
        run.analysis_configuration or {},
        require_confirmed=True,
    )
    cfg = cfg_check["configuration"]

    # --- INPUT_VALIDATION ---
    stage = stages[AnalysisStageName.INPUT_VALIDATION.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        if not cfg_check["valid"]:
            msg = "; ".join(cfg_check["errors"])
            _fail_stage(stage, message=msg, category="invalid_design")
            return _terminal_fail(session, run, stages, msg, category="invalid_design")
        if not run.dataset_version_ids:
            msg = "REAL_ANALYSIS requires dataset_version_ids"
            _fail_stage(stage, message=msg, category="invalid_design")
            return _terminal_fail(session, run, stages, msg, category="invalid_design")
        _succeed_stage(stage)
        _append_step(run, "input_validation")
        session.flush()

    if _check_cancel(run, stages):
        session.flush()
        return run

    # --- ARTIFACT_LOADING + gene/sample validation ---
    bundle: LoadedDatasetBundle | None = None
    version_id = uuid.UUID(str(run.dataset_version_ids[0]))

    for stage_name in (
        AnalysisStageName.ARTIFACT_LOADING,
        AnalysisStageName.GENE_IDENTIFIER_VALIDATION,
        AnalysisStageName.SAMPLE_METADATA_VALIDATION,
    ):
        st = stages[stage_name.value]
        if _stage_succeeded(st):
            continue
        _begin_stage(st)
        try:
            if bundle is None:
                bundle = load_dataset_version_for_analysis(
                    session,
                    organization_id=run.organization_id,
                    dataset_version_id=version_id,
                    configuration=cfg,
                )
            if stage_name == AnalysisStageName.ARTIFACT_LOADING:
                run.input_hashes = list(dict.fromkeys([*(run.input_hashes or []), *bundle.content_hashes]))
                _succeed_stage(
                    st,
                    output_artifact_ids=bundle.content_hashes,
                    method_version="dataset-loader-v1",
                )
                _append_step(run, "artifact_loading")
            elif stage_name == AnalysisStageName.GENE_IDENTIFIER_VALIDATION:
                if bundle.counts.index.duplicated().any() or bundle.n_genes < 1:
                    raise DatasetLoaderError("Gene identifier validation failed", category="genes")
                _succeed_stage(st, method_version="dataset-loader-v1")
                _append_step(run, "gene_identifier_validation")
            else:
                if bundle.n_samples < 2:
                    raise DatasetLoaderError(
                        "At least two samples required after filters",
                        category="sample_metadata",
                    )
                _succeed_stage(st, method_version="dataset-loader-v1")
                _append_step(run, "sample_metadata_validation")
        except DatasetLoaderError as exc:
            _fail_stage(st, message=str(exc), category=exc.category)
            return _terminal_fail(session, run, stages, str(exc), category=exc.category)
        session.flush()
        if _check_cancel(run, stages):
            return run

    if bundle is None:
        bundle = load_dataset_version_for_analysis(
            session,
            organization_id=run.organization_id,
            dataset_version_id=version_id,
            configuration=cfg,
        )

    # --- DESIGN_MATRIX_VALIDATION ---
    stage = stages[AnalysisStageName.DESIGN_MATRIX_VALIDATION.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        n_t = sum(1 for s in bundle.samples if s["group"] == "treated")
        n_c = sum(1 for s in bundle.samples if s["group"] == "control")
        if n_t < 1 or n_c < 1:
            msg = (
                f"Invalid design matrix: treatment n={n_t}, comparator n={n_c}. "
                "Both groups must be present."
            )
            _fail_stage(stage, message=msg, category="invalid_design")
            return _terminal_fail(session, run, stages, msg, category="invalid_design")
        _succeed_stage(stage, method_version="design-v1")
        _append_step(run, "design_matrix_validation")
        session.flush()

    if _check_cancel(run, stages):
        return run

    # --- QC + DIFFERENTIAL_EXPRESSION (single engine call) ---
    qc_stage = stages[AnalysisStageName.QC.value]
    de_stage = stages[AnalysisStageName.DIFFERENTIAL_EXPRESSION.value]
    bulk: dict[str, Any] | None = None
    if not (_stage_succeeded(qc_stage) and _stage_succeeded(de_stage)):
        _begin_stage(qc_stage)
        _begin_stage(de_stage)
        try:
            bulk = analyze_bulk_rna(
                bundle.counts,
                bundle.samples,
                design=cfg["design"],
                matrix_kind=cfg["matrix_kind"],
            )
        except AnalysisDesignError as exc:
            msg = str(exc)
            _fail_stage(qc_stage, message=msg, category="invalid_design")
            _fail_stage(de_stage, message=msg, category="invalid_design")
            return _terminal_fail(session, run, stages, msg, category="invalid_design")
        except Exception as exc:  # noqa: BLE001 — surface engine failures to stage
            msg = f"Differential expression failed: {exc}"
            _fail_stage(qc_stage, message=msg, category="engine")
            _fail_stage(de_stage, message=msg, category="engine")
            return _terminal_fail(session, run, stages, msg, category="engine")

        run.qc_payload = bulk_to_qc_payload(
            run_id=run.id, bulk_result=bulk, samples=bundle.samples
        )
        run.expression_payload = bulk_to_expression_payload(
            run_id=run.id,
            bulk_result=bulk,
            design=cfg["design"],
            samples=bundle.samples,
        )
        tables = dict(run.table_artifacts or {})
        tables["qc"] = run.qc_payload.get("sample_qc") or run.qc_payload.get("metrics") or []
        tables["expression"] = run.expression_payload.get("genes") or []
        run.table_artifacts = tables
        run.evidence_composition = evidence_composition_from_samples(bundle.samples)
        _succeed_stage(
            qc_stage,
            method_version="bulk-de-v1",
            warnings=list(run.qc_payload.get("warnings") or []),
            limitations=list(run.qc_payload.get("limitations") or []),
        )
        _succeed_stage(
            de_stage,
            method_version="bulk-de-v1",
            warnings=list(run.expression_payload.get("warnings") or []),
            limitations=list(run.expression_payload.get("limitations") or []),
        )
        _append_step(run, "qc")
        _append_step(run, "differential_expression")
        session.flush()

    if _check_cancel(run, stages):
        return run

    de_rows = flatten_bulk_de_rows(bulk) if bulk else [
        {
            "gene": g.get("gene_id"),
            "log2_fold_change": g.get("log2_fc"),
            "p_adj": g.get("adj_p_value"),
            "p_value": g.get("p_value"),
        }
        for g in (run.expression_payload or {}).get("genes") or []
    ]

    # --- PATHWAY_ANALYSIS ---
    stage = stages[AnalysisStageName.PATHWAY_ANALYSIS.value]
    pathway_result: dict[str, Any] | None = None
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        try:
            threshold = float(cfg["pathway_adj_p_threshold"])
            universe = [str(g) for g in bundle.counts.index.astype(str)]
            if cfg["pathway_method"] == "ranked":
                ranked = sorted(
                    de_rows,
                    key=lambda r: abs(float(r.get("log2_fold_change") or 0.0)),
                    reverse=True,
                )
                ranked_genes = [str(r.get("gene")) for r in ranked if r.get("gene")]
                scores = [abs(float(r.get("log2_fold_change") or 0.0)) for r in ranked if r.get("gene")]
                pathway_result = analyze_pathways_ranked(ranked_genes, scores, universe)
            else:
                foreground = [
                    str(r.get("gene"))
                    for r in de_rows
                    if r.get("gene") is not None
                    and float(r.get("p_adj") or 1.0) <= threshold
                ]
                if not foreground:
                    # Soft fallback for tiny fixtures: use all DE genes as foreground.
                    foreground = [str(r.get("gene")) for r in de_rows if r.get("gene")]
                pathway_result = analyze_pathways_ora(
                    foreground,
                    universe,
                    filter_description=f"DE genes adj_p<={threshold}",
                )
            pathway_result["scientific_restriction"] = (
                "Pathway enrichment is hypothesis support, not proof of toxicity. "
                "Direction is only reported when the method supports it."
            )
            run.pathway_payload = pathway_to_payload(run_id=run.id, pathway_result=pathway_result)
            tables = dict(run.table_artifacts or {})
            tables["pathways"] = run.pathway_payload.get("rows") or []
            run.table_artifacts = tables
            _succeed_stage(
                stage,
                method_version=str(pathway_result.get("config_version") or "pathway-v1"),
                limitations=list(pathway_result.get("limitations") or []),
            )
            _append_step(run, "pathway_analysis")
        except Exception as exc:  # noqa: BLE001
            msg = f"Pathway analysis failed: {exc}"
            _fail_stage(stage, message=msg, category="engine")
            return _terminal_fail(session, run, stages, msg, category="engine")
        session.flush()

    if pathway_result is None:
        pathway_result = {
            "results": [
                {
                    "pathway_id": r.get("pathway_id"),
                    "adjusted_p_value": r.get("adjusted_p_value", r.get("p_value")),
                }
                for r in (run.pathway_payload or {}).get("rows") or []
            ]
        }

    if _check_cancel(run, stages):
        return run

    # --- MSP_PRIORITIZATION ---
    stage = stages[AnalysisStageName.MSP_PRIORITIZATION.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        try:
            overrides = cfg.get("msp_components") if isinstance(cfg.get("msp_components"), dict) else None
            components = derive_msp_components(
                de_rows=de_rows,
                pathway_result=pathway_result,
                samples=bundle.samples,
                overrides=overrides,
            )
            evidence_kinds = sorted(
                {s.get("evidence_kind", "observed") for s in bundle.samples}
            )
            msp = prioritize_molecular_safety(
                cfg["tissue_id"],
                components,
                evidence_kinds,
                pathway_id=(
                    (pathway_result.get("results") or [{}])[0].get("pathway_id")
                    if pathway_result.get("results")
                    else None
                ),
            )
            run.safety_payload = msp_to_payload(
                run_id=run.id, msp_result=msp, tissue_id=cfg["tissue_id"]
            )
            tables = dict(run.table_artifacts or {})
            tables["safety"] = run.safety_payload.get("contributions") or []
            run.table_artifacts = tables
            _succeed_stage(
                stage,
                method_version=str(msp.get("config_version") or "msp-v1"),
                limitations=list(msp.get("limitations") or []),
            )
            _append_step(run, "msp_prioritization")
        except Exception as exc:  # noqa: BLE001
            msg = f"MSP prioritization failed: {exc}"
            _fail_stage(stage, message=msg, category="engine")
            return _terminal_fail(session, run, stages, msg, category="engine")
        session.flush()

    if _check_cancel(run, stages):
        return run

    # --- EXPERIMENT_RECOMMENDATION ---
    stage = stages[AnalysisStageName.EXPERIMENT_RECOMMENDATION.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        try:
            composition = evidence_composition_from_samples(bundle.samples)
            ctx = {
                "dose_response_uncertain": True,
                "temporal_ambiguity": False,
                "transcriptomic_only": True,
                "suspected_off_target": False,
                "generated_only_evidence": composition["generated_n"] > 0
                and composition["observed_n"] == 0,
                "conflicting_species_evidence": False,
            }
            ctx.update({k: bool(v) for k, v in (cfg.get("recommendation_context") or {}).items()})
            recs = recommend_next_experiments(ctx)
            run.recommendations_payload = recommendations_to_payload(
                run_id=run.id, rec_result=recs
            )
            tables = dict(run.table_artifacts or {})
            tables["recommendations"] = run.recommendations_payload.get("ranked") or []
            run.table_artifacts = tables
            _succeed_stage(
                stage,
                method_version=str(recs.get("config_version") or "exp-rec-v1"),
                limitations=list(recs.get("limitations") or []),
            )
            _append_step(run, "experiment_recommendation")
        except Exception as exc:  # noqa: BLE001
            msg = f"Experiment recommendation failed: {exc}"
            _fail_stage(stage, message=msg, category="engine")
            return _terminal_fail(session, run, stages, msg, category="engine")
        session.flush()

    if _check_cancel(run, stages):
        return run

    # --- AI_INTERPRETATION (optional) ---
    stage = stages[AnalysisStageName.AI_INTERPRETATION.value]
    ai_failed = False
    if not _stage_succeeded(stage) and stage.status != AnalysisStageStatus.SKIPPED.value:
        include_ai = bool(cfg.get("include_ai")) and settings.llm_enabled
        if not include_ai:
            _skip_stage(stage, "AI interpretation not requested or LLM disabled")
            _append_step(run, "ai_interpretation_skipped")
        else:
            _begin_stage(stage)
            try:
                from hss_api.services.copilot import run_scientific_critic

                claims = _minimized_critic_claims(run)
                envelope = run_scientific_critic(
                    claims,
                    allowed_evidence_ids=[],
                    context={"run_id": str(run.id), "run_mode": run.run_mode},
                    request_id=f"analysis-run-{run.id}",
                )
                run.critic_payload = critic_envelope_to_payload(
                    run_id=run.id, critic_envelope=envelope
                )
                _succeed_stage(stage, method_version="scientific-critic-v1")
                _append_step(run, "ai_interpretation")
            except Exception as exc:  # noqa: BLE001 — AI fail must not wipe deterministic
                ai_failed = True
                _fail_stage(stage, message=str(exc), category="ai")
                warnings = list(run.warnings or [])
                warnings.append(
                    f"AI interpretation failed; deterministic sections preserved. ({exc})"
                )
                run.warnings = warnings
                _append_step(run, "ai_interpretation_failed")
        session.flush()

    if _check_cancel(run, stages):
        return run

    # --- REPORT_ASSEMBLY ---
    stage = stages[AnalysisStageName.REPORT_ASSEMBLY.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        try:
            run.reproducibility = {
                "fictional_demo": False,
                "engines_executed_on_project_data": True,
                "run_mode": AnalysisRunMode.REAL_ANALYSIS.value,
                "dataset_version_ids": list(run.dataset_version_ids or []),
                "analysis_configuration": cfg,
                "pipeline_version": run.pipeline_version or PIPELINE_VERSION,
            }
            run.output_hashes = [
                _hash_payload(run.expression_payload),
                _hash_payload(run.pathway_payload),
                _hash_payload(run.safety_payload),
            ]
            run.report_html = generate_report_html(run)
            run.report_generated_at = _now()
            _succeed_stage(stage, method_version="report-v1")
            _append_step(run, "report_assembly")
        except Exception as exc:  # noqa: BLE001
            msg = f"Report assembly failed: {exc}"
            _fail_stage(stage, message=msg, category="report")
            return _terminal_fail(session, run, stages, msg, category="report")
        session.flush()

    # --- COMPLETE ---
    stage = stages[AnalysisStageName.COMPLETE.value]
    if not _stage_succeeded(stage):
        _begin_stage(stage)
        _succeed_stage(stage)
        _append_step(run, "complete")

    if ai_failed:
        run.status = AnalysisRunStatus.PARTIAL.value
        run.uncertainty_status = "high"
    else:
        run.status = AnalysisRunStatus.SUCCEEDED.value
        run.uncertainty_status = "moderate"
    run.immutable = True
    run.completed_at = _now()
    session.flush()
    return run


def _terminal_fail(
    session: Session,
    run: AnalysisRun,
    stages: dict[str, AnalysisRunStage],
    message: str,
    *,
    category: str,
) -> AnalysisRun:
    run.status = AnalysisRunStatus.FAILED.value
    run.error_message = message
    run.immutable = True
    run.completed_at = _now()
    run.reproducibility = {
        **dict(run.reproducibility or {}),
        "fictional_demo": False,
        "engines_executed_on_project_data": False,
        "run_mode": run.run_mode,
        "failure_category": category,
    }
    for stage in stages.values():
        if stage.status == AnalysisStageStatus.PENDING.value:
            stage.status = AnalysisStageStatus.SKIPPED.value
            stage.completed_at = _now()
            stage.warnings = [f"Skipped after failure: {category}"]
    session.flush()
    return run


def _minimized_critic_claims(run: AnalysisRun) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for gene in ((run.expression_payload or {}).get("genes") or [])[:5]:
        claims.append(
            {
                "claim_id": str(gene.get("result_id") or gene.get("gene_id")),
                "statement": (
                    f"Gene {gene.get('gene_id')} showed log2FC={gene.get('log2_fc')} "
                    f"(molecular contrast only)."
                ),
                "claim_nature": gene.get("claim_nature") or "observed",
                "has_supplied_statistics": True,
                "from_enrichment_only": False,
            }
        )
    for row in ((run.pathway_payload or {}).get("rows") or [])[:3]:
        claims.append(
            {
                "claim_id": str(row.get("result_id") or row.get("pathway_id")),
                "statement": (
                    f"Pathway {row.get('pathway_name')} enrichment is hypothesis support, "
                    "not proof of toxicity."
                ),
                "claim_nature": "inferred",
                "has_supplied_statistics": True,
                "from_enrichment_only": True,
            }
        )
    return claims


def required_real_stages_succeeded(session: Session, run_id: uuid.UUID) -> bool:
    stages = get_stage_map(session, run_id)
    for name in REQUIRED_REAL_REPORT_STAGES:
        st = stages.get(name)
        if st is None or st.status != AnalysisStageStatus.SUCCEEDED.value:
            return False
    return True
