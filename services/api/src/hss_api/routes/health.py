"""Liveness, readiness, and version endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from hss_api import __version__
from hss_api.config import Settings, get_settings
from hss_api.db.session import check_database_ready, get_db
from hss_api.logging import get_logger
from hss_api.observability.shutdown import get_shutdown_gate
from hss_api.schemas.health import LiveResponse, ReadyResponse, VersionResponse

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health/live", response_model=LiveResponse)
def live() -> LiveResponse:
    return LiveResponse(status="ok")


@router.get("/health/ready", response_model=ReadyResponse)
def ready(response: Response, _session: Session = Depends(get_db)) -> ReadyResponse:
    if not get_shutdown_gate().ready():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="unavailable", database="draining")
    try:
        check_database_ready()
    except SQLAlchemyError:
        logger.exception("database_ready_check_failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="unavailable", database="down")
    return ReadyResponse(status="ok", database="up")


@router.get("/version", response_model=VersionResponse)
def version(settings: Settings = Depends(get_settings)) -> VersionResponse:
    return VersionResponse(
        name="hss-api",
        version=settings.app_version or __version__,
        git_sha=settings.git_sha,
        app_env=settings.app_env,
    )
