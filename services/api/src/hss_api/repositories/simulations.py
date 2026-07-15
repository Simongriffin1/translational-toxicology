"""Repositories for simulation / provider entities."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from hss_api.models.enums import JobStatus, SimulationRunStatus
from hss_api.models.job import Job
from hss_api.models.simulation import (
    ExpressionArtifact,
    ModelInputArtifact,
    ModelOutputArtifact,
    ProviderJob,
    SimulationRequest,
    SimulationRun,
)


class SimulationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_request(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        model_id: str,
        kind: str,
        query: dict[str, Any],
        request_metadata: dict[str, Any],
        request_hash: str,
        provider_mode: str,
        expected_gene_order: list[str] | None,
    ) -> SimulationRequest:
        row = SimulationRequest(
            project_id=project_id,
            organization_id=organization_id,
            created_by=created_by,
            model_id=model_id,
            kind=kind,
            query=query,
            request_metadata=request_metadata,
            request_hash=request_hash,
            provider_mode=provider_mode,
            expected_gene_order=expected_gene_order,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def create_run(
        self,
        *,
        request: SimulationRequest,
        provider_mode: str,
    ) -> SimulationRun:
        run = SimulationRun(
            simulation_request_id=request.id,
            project_id=request.project_id,
            organization_id=request.organization_id,
            status=SimulationRunStatus.QUEUED.value,
            provider_mode=provider_mode,
            model_id=request.model_id,
            request_hash=request.request_hash,
            evidence_kind="generated",
            provenance={},
        )
        self.session.add(run)
        self.session.flush()
        return run

    def enqueue_job(self, *, run: SimulationRun) -> tuple[Job, ProviderJob]:
        job = Job(
            job_type="transcriptomic_generation",
            status=JobStatus.QUEUED.value,
            payload={
                "simulation_run_id": str(run.id),
                "organization_id": str(run.organization_id),
                "project_id": str(run.project_id),
            },
            attempts=0,
            max_attempts=3,
        )
        self.session.add(job)
        self.session.flush()
        provider_job = ProviderJob(
            simulation_run_id=run.id,
            job_id=job.id,
            status=SimulationRunStatus.QUEUED.value,
            attempts=0,
            progress=0.0,
        )
        self.session.add(provider_job)
        self.session.flush()
        return job, provider_job

    def get_run_in_project(self, run_id: uuid.UUID, project_id: uuid.UUID) -> SimulationRun | None:
        stmt = (
            select(SimulationRun)
            .where(SimulationRun.id == run_id, SimulationRun.project_id == project_id)
            .options(
                selectinload(SimulationRun.request),
                selectinload(SimulationRun.provider_jobs),
                selectinload(SimulationRun.expression_artifacts),
                selectinload(SimulationRun.input_artifacts),
                selectinload(SimulationRun.output_artifacts),
            )
        )
        return self.session.scalar(stmt)

    def get_run_in_project_any(self, run_id: uuid.UUID) -> SimulationRun | None:
        stmt = (
            select(SimulationRun)
            .where(SimulationRun.id == run_id)
            .options(
                selectinload(SimulationRun.request),
                selectinload(SimulationRun.provider_jobs),
                selectinload(SimulationRun.expression_artifacts),
                selectinload(SimulationRun.input_artifacts),
                selectinload(SimulationRun.output_artifacts),
            )
        )
        return self.session.scalar(stmt)

    def list_runs_for_project(self, project_id: uuid.UUID) -> list[SimulationRun]:
        stmt = (
            select(SimulationRun)
            .where(SimulationRun.project_id == project_id)
            .options(
                selectinload(SimulationRun.request),
                selectinload(SimulationRun.provider_jobs),
                selectinload(SimulationRun.expression_artifacts),
                selectinload(SimulationRun.input_artifacts),
                selectinload(SimulationRun.output_artifacts),
            )
            .order_by(SimulationRun.created_at.desc())
        )
        return list(self.session.scalars(stmt).all())

    def mark_running(self, run: SimulationRun, provider_job: ProviderJob) -> None:
        now = datetime.now(UTC)
        run.status = SimulationRunStatus.RUNNING.value
        run.started_at = now
        provider_job.status = SimulationRunStatus.RUNNING.value
        provider_job.progress = 0.1
        provider_job.attempts += 1
        if provider_job.job_id:
            job = self.session.get(Job, provider_job.job_id)
            if job is not None:
                job.status = JobStatus.RUNNING.value
                job.attempts += 1

    def mark_succeeded(
        self,
        run: SimulationRun,
        provider_job: ProviderJob,
        *,
        package_version: str | None,
        mode_label: str,
        warning: str,
        latency_ms: int | None,
        provenance: dict[str, Any],
    ) -> None:
        now = datetime.now(UTC)
        run.status = SimulationRunStatus.SUCCEEDED.value
        run.finished_at = now
        run.package_version = package_version
        run.mode_label = mode_label
        run.warning = warning
        run.latency_ms = latency_ms
        run.provenance = provenance
        run.error_message = None
        provider_job.status = SimulationRunStatus.SUCCEEDED.value
        provider_job.progress = 1.0
        provider_job.last_error = None
        if provider_job.job_id:
            job = self.session.get(Job, provider_job.job_id)
            if job is not None:
                job.status = JobStatus.SUCCEEDED.value
                job.last_error = None

    def mark_failed(
        self,
        run: SimulationRun,
        provider_job: ProviderJob,
        *,
        error_message: str,
        timed_out: bool = False,
    ) -> None:
        now = datetime.now(UTC)
        status = (
            SimulationRunStatus.TIMED_OUT.value if timed_out else SimulationRunStatus.FAILED.value
        )
        run.status = status
        run.finished_at = now
        run.error_message = error_message
        provider_job.status = status
        provider_job.last_error = error_message
        if provider_job.job_id:
            job = self.session.get(Job, provider_job.job_id)
            if job is not None:
                job.status = JobStatus.TIMED_OUT.value if timed_out else JobStatus.FAILED.value
                job.last_error = error_message

    def add_input_artifact(
        self,
        *,
        run: SimulationRun,
        content_hash: str,
        storage_key: str,
    ) -> ModelInputArtifact:
        row = ModelInputArtifact(
            simulation_run_id=run.id,
            content_hash=content_hash,
            storage_key=storage_key,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def add_output_artifact(
        self,
        *,
        run: SimulationRun,
        content_hash: str,
        storage_key: str,
        is_raw_provider_response: bool,
    ) -> ModelOutputArtifact:
        row = ModelOutputArtifact(
            simulation_run_id=run.id,
            content_hash=content_hash,
            storage_key=storage_key,
            is_raw_provider_response=is_raw_provider_response,
            immutable=True,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def add_expression_artifact(
        self,
        *,
        run: SimulationRun,
        content_hash: str,
        storage_key: str,
        gene_order: list[str],
        n_samples: int,
        n_genes: int,
        mode_label: str,
    ) -> ExpressionArtifact:
        row = ExpressionArtifact(
            simulation_run_id=run.id,
            content_hash=content_hash,
            storage_key=storage_key,
            gene_order=gene_order,
            n_samples=n_samples,
            n_genes=n_genes,
            evidence_kind="generated",
            mode_label=mode_label,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def get_provider_job_for_run(self, run_id: uuid.UUID) -> ProviderJob | None:
        stmt = select(ProviderJob).where(ProviderJob.simulation_run_id == run_id)
        return self.session.scalar(stmt)
