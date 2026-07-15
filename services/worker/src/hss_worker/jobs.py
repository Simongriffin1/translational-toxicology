"""PostgreSQL job queue helpers with leasing for transcriptomic + analysis pipelines."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from hss_api.models import Job
from hss_api.models.enums import JobStatus


@dataclass(frozen=True, slots=True)
class JobClaim:
    job_id: str
    job_type: str
    attempts: int
    payload: dict[str, object]


def count_pending_jobs(session: Session) -> int:
    stmt = select(Job).where(Job.status.in_([JobStatus.PENDING.value, JobStatus.QUEUED.value]))
    return len(list(session.scalars(stmt).all()))


def list_pending_job_stubs(session: Session, *, limit: int = 10) -> list[JobClaim]:
    """Return queued/pending jobs without leasing."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    stmt = (
        select(Job)
        .where(Job.status.in_([JobStatus.PENDING.value, JobStatus.QUEUED.value]))
        .order_by(Job.created_at.asc())
        .limit(limit)
    )
    return [
        JobClaim(
            job_id=str(job.id),
            job_type=job.job_type,
            attempts=job.attempts,
            payload=dict(job.payload or {}),
        )
        for job in session.scalars(stmt).all()
    ]


def claim_next_job(
    session: Session,
    *,
    worker_id: str,
    lease_seconds: int = 300,
) -> Job | None:
    """Claim the oldest queued job with a short lease."""
    now = datetime.now(UTC)
    stmt = (
        select(Job)
        .where(
            or_(
                Job.status.in_([JobStatus.PENDING.value, JobStatus.QUEUED.value]),
                (
                    (Job.status == JobStatus.RUNNING.value)
                    & (Job.lease_expires_at.is_not(None))
                    & (Job.lease_expires_at < now)
                ),
            )
        )
        .order_by(Job.created_at.asc())
        .limit(1)
    )
    job = session.scalar(stmt)
    if job is None:
        return None
    job.status = JobStatus.RUNNING.value
    job.lease_owner = worker_id
    job.lease_expires_at = now + timedelta(seconds=lease_seconds)
    session.flush()
    return job


def process_claimed_job(session: Session, job: Job, settings: object) -> None:
    """Dispatch a claimed job to its handler."""
    from hss_api.config import Settings
    from hss_api.models.enums import AnalysisRunStatus
    from hss_api.services.analysis_pipeline import (
        AnalysisPipelineError,
        execute_analysis_run,
    )
    from hss_api.services.transcriptomic import execute_simulation_run
    from hss_scientific.transcriptomic.errors import ProviderError

    assert isinstance(settings, Settings)

    if job.job_type == "analysis_pipeline":
        run_id_raw = (job.payload or {}).get("analysis_run_id")
        if not isinstance(run_id_raw, str):
            job.status = JobStatus.FAILED.value
            job.last_error = "payload.analysis_run_id missing"
            session.flush()
            return
        try:
            run = execute_analysis_run(session, settings, uuid.UUID(run_id_raw))
            if run.status in {
                AnalysisRunStatus.SUCCEEDED.value,
                AnalysisRunStatus.PARTIAL.value,
                AnalysisRunStatus.CANCELED.value,
            }:
                job.status = JobStatus.SUCCEEDED.value
            elif run.status == AnalysisRunStatus.FAILED.value:
                job.status = JobStatus.FAILED.value
                job.last_error = run.error_message
            else:
                job.status = JobStatus.SUCCEEDED.value
        except AnalysisPipelineError as exc:
            job.status = JobStatus.FAILED.value
            job.last_error = str(exc)
            # Non-retryable design errors stay failed.
            if not exc.retryable:
                job.attempts = job.max_attempts
        session.flush()
        return

    if job.job_type != "transcriptomic_generation":
        job.status = JobStatus.FAILED.value
        job.last_error = f"unsupported job_type: {job.job_type}"
        session.flush()
        return

    run_id_raw = (job.payload or {}).get("simulation_run_id")
    if not isinstance(run_id_raw, str):
        job.status = JobStatus.FAILED.value
        job.last_error = "payload.simulation_run_id missing"
        session.flush()
        return

    try:
        execute_simulation_run(session, settings, uuid.UUID(run_id_raw))
    except ProviderError as exc:
        # Status already recorded on SimulationRun / ProviderJob.
        job.last_error = exc.message
        if job.status == JobStatus.RUNNING.value:
            job.status = JobStatus.FAILED.value
        session.flush()
