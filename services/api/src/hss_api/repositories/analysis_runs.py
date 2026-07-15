"""Persistence for AnalysisRun result packages."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.config import Settings, get_settings
from hss_api.models.analysis_run import AnalysisRun, AnalysisRunStage
from hss_api.models.enums import AnalysisRunMode, AnalysisRunStatus, JobStatus
from hss_api.models.job import Job
from hss_api.services.analysis_pipeline import (
    AnalysisPipelineError,
    create_pending_stages,
    execute_analysis_run,
    normalize_analysis_configuration,
    required_real_stages_succeeded,
    validate_analysis_configuration,
)
from hss_api.services.analysis_report import PIPELINE_VERSION, build_demo_fixture, generate_report_html


class AnalysisRunImmutableError(Exception):
    """Raised when attempting to mutate a completed analysis run."""


class AnalysisRunValidationError(Exception):
    """Raised when create/rerun parameters violate product safety rules."""


class AnalysisRunRepository:
    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()

    def list_for_project(self, project_id: uuid.UUID) -> list[AnalysisRun]:
        stmt = (
            select(AnalysisRun)
            .where(AnalysisRun.project_id == project_id)
            .order_by(AnalysisRun.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def get_in_project(
        self, project_id: uuid.UUID, run_id: uuid.UUID
    ) -> AnalysisRun | None:
        stmt = select(AnalysisRun).where(
            AnalysisRun.project_id == project_id,
            AnalysisRun.id == run_id,
        )
        return self._session.scalars(stmt).first()

    def list_stages(self, run_id: uuid.UUID) -> list[AnalysisRunStage]:
        stmt = (
            select(AnalysisRunStage)
            .where(AnalysisRunStage.analysis_run_id == run_id)
            .order_by(AnalysisRunStage.sequence.asc())
        )
        return list(self._session.scalars(stmt).all())

    def create(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        candidate_ids: list[uuid.UUID],
        experiment_definition_id: uuid.UUID | None,
        dataset_version_ids: list[uuid.UUID],
        simulation_run_id: uuid.UUID | None,
        model_name: str | None,
        model_version: str | None,
        pipeline_version: str,
        run_mode: str,
        analysis_configuration: dict[str, Any] | None = None,
        use_demo_fixture: bool | None = None,
        outcome: str = "pending",
        include_generated: bool = True,
        seed: int | None = None,
        parent: AnalysisRun | None = None,
    ) -> AnalysisRun:
        mode = self._resolve_run_mode(run_mode=run_mode, use_demo_fixture=use_demo_fixture)

        run_id = uuid.uuid4()
        version_group_id = parent.version_group_id if parent else uuid.uuid4()
        version = (parent.version + 1) if parent else 1
        cfg = normalize_analysis_configuration(analysis_configuration)

        run = AnalysisRun(
            id=run_id,
            project_id=project_id,
            organization_id=organization_id,
            created_by=created_by,
            version_group_id=version_group_id,
            version=version,
            parent_run_id=parent.id if parent else None,
            status=AnalysisRunStatus.PENDING.value,
            immutable=False,
            run_mode=mode,
            analysis_configuration=cfg,
            cancel_requested=False,
            candidate_ids=[str(c) for c in candidate_ids],
            experiment_definition_id=experiment_definition_id,
            dataset_version_ids=[str(d) for d in dataset_version_ids],
            simulation_run_id=simulation_run_id,
            model_name=model_name,
            model_version=model_version,
            pipeline_version=pipeline_version or PIPELINE_VERSION,
            evidence_composition={},
            uncertainty_status="unknown",
            warnings=[],
            table_artifacts={},
            input_hashes=[],
            output_hashes=[],
            processing_steps=[],
            seed=seed,
            reproducibility={},
        )
        self._session.add(run)
        self._session.flush()

        if mode == AnalysisRunMode.FICTIONAL_DEMO.value:
            return self._create_fictional(
                run,
                outcome=outcome,
                include_generated=include_generated,
                candidate_ids=candidate_ids,
                experiment_definition_id=experiment_definition_id,
                dataset_version_ids=dataset_version_ids,
                simulation_run_id=simulation_run_id,
                model_name=model_name,
                model_version=model_version,
            )

        if mode == AnalysisRunMode.LEGACY_UNCLASSIFIED.value:
            raise AnalysisRunValidationError(
                "Cannot create new runs as LEGACY_UNCLASSIFIED; "
                "choose REAL_ANALYSIS or FICTIONAL_DEMO explicitly."
            )

        # REAL_ANALYSIS
        if outcome in {"succeeded", "partial"} and not dataset_version_ids:
            raise AnalysisRunValidationError(
                "REAL_ANALYSIS cannot invent succeeded/partial fixtures. "
                "Provide dataset_version_ids and start the pipeline, "
                "or use run_mode=FICTIONAL_DEMO."
            )
        if outcome == "empty":
            run.status = AnalysisRunStatus.SUCCEEDED.value
            run.immutable = True
            run.completed_at = datetime.now(timezone.utc)
            run.warnings = ["Run completed with no analysis section payloads."]
            run.processing_steps = ["ingest_links"]
            run.reproducibility = {
                "fictional_demo": False,
                "engines_executed_on_project_data": False,
                "run_mode": mode,
            }
            self._session.flush()
            return run
        if outcome == "failed":
            run.status = AnalysisRunStatus.FAILED.value
            run.immutable = True
            run.completed_at = datetime.now(timezone.utc)
            run.error_message = "Analysis failed before section artifacts were produced."
            run.warnings = ["Failed run: section payloads are empty by design."]
            run.uncertainty_status = "high"
            run.processing_steps = ["ingest_links", "failed"]
            run.reproducibility = {
                "fictional_demo": False,
                "engines_executed_on_project_data": False,
                "run_mode": mode,
            }
            self._session.flush()
            return run

        if not dataset_version_ids:
            raise AnalysisRunValidationError(
                "REAL_ANALYSIS requires nonempty dataset_version_ids."
            )
        cfg_check = validate_analysis_configuration(cfg, require_confirmed=False)
        if not cfg_check["valid"]:
            raise AnalysisRunValidationError(
                "Invalid analysis_configuration: " + "; ".join(cfg_check["errors"])
            )
        # Reject mixing: fictional markers must not appear on REAL creates.
        if cfg.get("fictional_demo") or cfg.get("use_demo_fixture"):
            raise AnalysisRunValidationError(
                "Cannot set fictional outputs / demo flags on REAL_ANALYSIS runs."
            )

        create_pending_stages(self._session, run)
        run.status = AnalysisRunStatus.PENDING.value
        run.reproducibility = {
            "fictional_demo": False,
            "engines_executed_on_project_data": False,
            "run_mode": mode,
            "awaiting_start": True,
        }
        self._session.flush()
        return run

    def _resolve_run_mode(
        self,
        *,
        run_mode: str | None,
        use_demo_fixture: bool | None,
    ) -> str:
        if run_mode:
            try:
                return AnalysisRunMode(run_mode).value
            except ValueError as exc:
                raise AnalysisRunValidationError(
                    f"Invalid run_mode: {run_mode}"
                ) from exc
        # Compat mapping for deprecated use_demo_fixture.
        if use_demo_fixture is True:
            return AnalysisRunMode.FICTIONAL_DEMO.value
        raise AnalysisRunValidationError(
            "run_mode is required (REAL_ANALYSIS | FICTIONAL_DEMO). "
            "Legacy use_demo_fixture=true maps to FICTIONAL_DEMO."
        )

    def _create_fictional(
        self,
        run: AnalysisRun,
        *,
        outcome: str,
        include_generated: bool,
        candidate_ids: list[uuid.UUID],
        experiment_definition_id: uuid.UUID | None,
        dataset_version_ids: list[uuid.UUID],
        simulation_run_id: uuid.UUID | None,
        model_name: str | None,
        model_version: str | None,
    ) -> AnalysisRun:
        if outcome == "empty":
            run.status = AnalysisRunStatus.SUCCEEDED.value
            run.immutable = True
            run.completed_at = datetime.now(timezone.utc)
            run.warnings = ["Run completed with no analysis section payloads."]
            run.processing_steps = ["ingest_links"]
            run.reproducibility = {
                "fictional_demo": True,
                "engines_executed_on_project_data": False,
                "run_mode": AnalysisRunMode.FICTIONAL_DEMO.value,
            }
            self._session.flush()
            return run

        if outcome == "failed":
            run.status = AnalysisRunStatus.FAILED.value
            run.immutable = True
            run.completed_at = datetime.now(timezone.utc)
            run.error_message = "Analysis failed before section artifacts were produced."
            run.warnings = ["Failed run: section payloads are empty by design."]
            run.uncertainty_status = "high"
            run.processing_steps = ["ingest_links", "failed"]
            run.reproducibility = {
                "fictional_demo": True,
                "engines_executed_on_project_data": False,
                "run_mode": AnalysisRunMode.FICTIONAL_DEMO.value,
            }
            self._session.flush()
            return run

        if outcome == "pending":
            run.status = AnalysisRunStatus.PENDING.value
            run.reproducibility = {
                "fictional_demo": True,
                "engines_executed_on_project_data": False,
                "run_mode": AnalysisRunMode.FICTIONAL_DEMO.value,
            }
            self._session.flush()
            return run

        if outcome not in {"succeeded", "partial"}:
            raise AnalysisRunValidationError(
                "FICTIONAL_DEMO requires outcome succeeded|partial|failed|empty|pending."
            )

        fixture = build_demo_fixture(
            run_id=run.id,
            candidate_ids=[str(c) for c in candidate_ids],
            experiment_definition_id=(
                str(experiment_definition_id) if experiment_definition_id else None
            ),
            dataset_version_ids=[str(d) for d in dataset_version_ids],
            simulation_run_id=str(simulation_run_id) if simulation_run_id else None,
            model_name=model_name,
            model_version=model_version,
            include_generated=include_generated,
        )
        self._apply_fixture(run, fixture)
        if outcome == "partial":
            run.recommendations_payload = None
            run.critic_payload = None
            tables = dict(run.table_artifacts or {})
            tables.pop("recommendations", None)
            run.table_artifacts = tables
            run.status = AnalysisRunStatus.PARTIAL.value
            run.warnings = list(run.warnings or []) + [
                "Partial run: recommendations and critic sections unavailable."
            ]
            run.uncertainty_status = "high"
        else:
            run.status = AnalysisRunStatus.SUCCEEDED.value
        run.immutable = True
        run.completed_at = datetime.now(timezone.utc)
        run.report_html = generate_report_html(run)
        run.report_generated_at = datetime.now(timezone.utc)
        self._session.flush()
        return run

    def _apply_fixture(self, run: AnalysisRun, fixture: dict[str, Any]) -> None:
        run.evidence_composition = fixture["evidence_composition"]
        run.uncertainty_status = str(fixture["uncertainty_status"])
        run.warnings = list(fixture["warnings"])
        run.qc_payload = fixture["qc_payload"]
        run.expression_payload = fixture["expression_payload"]
        run.pathway_payload = fixture["pathway_payload"]
        run.safety_payload = fixture["safety_payload"]
        run.recommendations_payload = fixture["recommendations_payload"]
        run.critic_payload = fixture["critic_payload"]
        run.table_artifacts = fixture["table_artifacts"]
        run.input_hashes = list(fixture["input_hashes"])
        run.output_hashes = list(fixture["output_hashes"])
        run.processing_steps = list(fixture["processing_steps"])
        run.seed = fixture.get("seed")
        repro = dict(fixture["reproducibility"])
        repro["run_mode"] = AnalysisRunMode.FICTIONAL_DEMO.value
        run.reproducibility = repro
        run.model_name = str(fixture.get("model_name") or run.model_name)
        run.model_version = str(fixture.get("model_version") or run.model_version)
        run.pipeline_version = str(fixture.get("pipeline_version") or run.pipeline_version)

    def ensure_mutable(self, run: AnalysisRun) -> None:
        if run.immutable:
            raise AnalysisRunImmutableError(
                "Completed analysis runs are immutable; create a new version via rerun."
            )

    def enqueue_pipeline_job(self, run: AnalysisRun) -> Job:
        job = Job(
            job_type="analysis_pipeline",
            status=JobStatus.QUEUED.value,
            payload={
                "analysis_run_id": str(run.id),
                "organization_id": str(run.organization_id),
                "project_id": str(run.project_id),
            },
            attempts=0,
            max_attempts=3,
        )
        self._session.add(job)
        self._session.flush()
        run.job_id = job.id
        self._session.flush()
        return job

    def start_run(self, run: AnalysisRun) -> AnalysisRun:
        """pending → queued/running; enqueue job or inline-execute for REAL_ANALYSIS."""
        self.ensure_mutable(run)
        if run.run_mode == AnalysisRunMode.LEGACY_UNCLASSIFIED.value:
            raise AnalysisRunValidationError(
                "LEGACY_UNCLASSIFIED runs cannot start as real analysis"
            )
        if run.run_mode == AnalysisRunMode.FICTIONAL_DEMO.value:
            raise AnalysisRunValidationError(
                "FICTIONAL_DEMO runs are packaged at create time; start is not applicable"
            )
        if run.run_mode != AnalysisRunMode.REAL_ANALYSIS.value:
            raise AnalysisRunValidationError(f"Cannot start run_mode={run.run_mode}")
        if run.status not in {
            AnalysisRunStatus.PENDING.value,
            AnalysisRunStatus.QUEUED.value,
        }:
            raise AnalysisRunValidationError(
                f"Cannot start run in status={run.status}"
            )
        cfg_check = validate_analysis_configuration(
            run.analysis_configuration or {},
            require_confirmed=True,
        )
        if not cfg_check["valid"]:
            raise AnalysisRunValidationError(
                "Cannot start: " + "; ".join(cfg_check["errors"])
            )

        self.enqueue_pipeline_job(run)
        run.status = AnalysisRunStatus.QUEUED.value
        repro = dict(run.reproducibility or {})
        repro.pop("awaiting_start", None)
        run.reproducibility = repro
        self._session.flush()

        if self._settings.analysis_pipeline_inline_execute:
            try:
                return execute_analysis_run(self._session, self._settings, run.id)
            except AnalysisPipelineError as exc:
                raise AnalysisRunValidationError(str(exc)) from exc
        return run

    def request_cancel(self, run: AnalysisRun) -> AnalysisRun:
        if run.immutable and run.status in {
            AnalysisRunStatus.SUCCEEDED.value,
            AnalysisRunStatus.FAILED.value,
            AnalysisRunStatus.CANCELED.value,
            AnalysisRunStatus.PARTIAL.value,
        }:
            raise AnalysisRunImmutableError("Terminal runs cannot be canceled")
        run.cancel_requested = True
        if run.status in {
            AnalysisRunStatus.PENDING.value,
            AnalysisRunStatus.QUEUED.value,
        }:
            run.status = AnalysisRunStatus.CANCELED.value
            run.immutable = True
            run.completed_at = datetime.now(timezone.utc)
            run.error_message = "Canceled before execution"
        self._session.flush()
        return run

    def regenerate_report(self, run: AnalysisRun) -> AnalysisRun:
        """Report HTML may be regenerated from frozen payloads without mutating science."""
        if run.run_mode == AnalysisRunMode.REAL_ANALYSIS.value:
            repro = run.reproducibility or {}
            if repro.get("fictional_demo") is True:
                raise AnalysisRunValidationError(
                    "REAL_ANALYSIS report refused: reproducibility marks fictional_demo"
                )
            if not required_real_stages_succeeded(self._session, run.id):
                raise AnalysisRunValidationError(
                    "REAL_ANALYSIS complete report requires QC, DE, pathway, MSP, "
                    "and recommendations stages to have succeeded"
                )
        run.report_html = generate_report_html(run)
        run.report_generated_at = datetime.now(timezone.utc)
        self._session.flush()
        return run

    def rerun(
        self,
        *,
        parent: AnalysisRun,
        created_by: uuid.UUID,
        run_mode: str | None = None,
        use_demo_fixture: bool | None = None,
        outcome: str = "pending",
        include_generated: bool = True,
        analysis_configuration: dict[str, Any] | None = None,
    ) -> AnalysisRun:
        mode = run_mode or parent.run_mode
        return self.create(
            project_id=parent.project_id,
            organization_id=parent.organization_id,
            created_by=created_by,
            candidate_ids=[uuid.UUID(str(c)) for c in (parent.candidate_ids or [])],
            experiment_definition_id=parent.experiment_definition_id,
            dataset_version_ids=[
                uuid.UUID(str(d)) for d in (parent.dataset_version_ids or [])
            ],
            simulation_run_id=parent.simulation_run_id,
            model_name=parent.model_name,
            model_version=parent.model_version,
            pipeline_version=parent.pipeline_version,
            run_mode=mode,
            analysis_configuration=(
                analysis_configuration
                if analysis_configuration is not None
                else dict(parent.analysis_configuration or {})
            ),
            use_demo_fixture=use_demo_fixture,
            outcome=outcome,
            include_generated=include_generated,
            seed=parent.seed,
            parent=parent,
        )
