"""Worker startup and single-cycle job processing with timing hooks."""

from __future__ import annotations

import argparse
import socket
import sys
import time
import uuid

from hss_api.config import clear_settings_cache, get_settings
from hss_api.db.session import check_database_ready, configure_engine, get_session_factory
from hss_api.logging import configure_logging, get_logger
from hss_api.observability import configure_error_tracking, configure_metrics, get_metrics
from hss_api.observability.shutdown import get_shutdown_gate
from hss_worker.jobs import claim_next_job, count_pending_jobs, process_claimed_job


def run_startup(*, once: bool = True, process_jobs: bool = True) -> int:
    """Configure logging/DB, optionally claim and process one job cycle.

    Returns process exit code (0 on success).
    """
    clear_settings_cache()
    settings = get_settings()
    settings.validate_for_startup()
    configure_logging(settings.log_level)
    configure_metrics(settings.metrics_backend)
    configure_error_tracking(settings.error_tracking_backend, dsn=settings.sentry_dsn)
    logger = get_logger(__name__)
    metrics = get_metrics()
    configure_engine(settings)

    try:
        check_database_ready()
    except Exception:
        logger.exception("worker_database_unavailable")
        return 1

    session = get_session_factory()()
    try:
        pending = count_pending_jobs(session)
        logger.info(
            "worker_startup_ok",
            app_env=settings.app_env,
            pending_jobs=pending,
            once=once,
            transcriptomic_mode=settings.transcriptomic_mode_label(),
        )
        if process_jobs and not get_shutdown_gate().is_draining:
            worker_id = f"{socket.gethostname()}:{uuid.uuid4()}"
            job = claim_next_job(session, worker_id=worker_id)
            if job is None:
                logger.info("worker_no_jobs")
            else:
                logger.info("worker_claimed_job", job_id=str(job.id), job_type=job.job_type)
                started = time.perf_counter()
                process_claimed_job(session, job, settings)
                duration_ms = (time.perf_counter() - started) * 1000.0
                metrics.timing(
                    "worker.job.duration_ms",
                    duration_ms,
                    tags={"job_type": job.job_type, "status": job.status},
                )
                metrics.incr("worker.job.completed", tags={"job_type": job.job_type})
                session.commit()
                logger.info(
                    "worker_job_finished",
                    job_id=str(job.id),
                    status=job.status,
                    duration_ms=round(duration_ms, 2),
                )
    except Exception:
        session.rollback()
        logger.exception("worker_cycle_failed")
        return 1
    finally:
        session.close()

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Human Safety Simulator worker")
    parser.add_argument(
        "--once",
        action="store_true",
        default=True,
        help="Run one poll cycle and exit (default)",
    )
    parser.add_argument(
        "--startup-only",
        action="store_true",
        help="Only check DB readiness; do not claim jobs",
    )
    args = parser.parse_args(argv)
    return run_startup(once=args.once, process_jobs=not args.startup_only)


if __name__ == "__main__":
    sys.exit(main())
