"""FastAPI application entrypoint."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from hss_api.config import get_settings
from hss_api.db.session import configure_engine
from hss_api.logging import configure_logging, get_logger
from hss_api.middleware.rate_limit import get_rate_limiter
from hss_api.middleware.rate_limit_middleware import RateLimitMiddleware
from hss_api.middleware.request_id import RequestIdMiddleware
from hss_api.middleware.secure_headers import SecureHeadersMiddleware
from hss_api.observability import configure_error_tracking, configure_metrics, get_shutdown_gate
from hss_api.routes import (
    admin,
    analyses,
    auth,
    candidates,
    copilot,
    evidence,
    experiments,
    health,
    ontology_mappings,
    organizations,
    projects,
    runs,
    simulations,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.validate_for_startup()
    configure_metrics(settings.metrics_backend)
    configure_error_tracking(
        settings.error_tracking_backend,
        dsn=settings.sentry_dsn,
    )
    logger = get_logger(__name__)
    logger.info(
        "api_startup",
        app_env=settings.app_env,
        version=settings.app_version,
        git_sha=settings.git_sha,
        auth_mode=settings.auth_mode,
        dev_auth_enabled=settings.dev_auth_enabled,
        llm_enabled=settings.llm_enabled,
        llm_data_use_approved=settings.llm_data_use_approved,
        metrics_backend=settings.metrics_backend,
        # CSRF note: cookie-auth CSRF not yet wired; Bearer tokens used today.
        csrf_protection_ready=settings.csrf_protection_ready,
    )
    yield
    get_shutdown_gate().begin_drain()
    logger.info("api_shutdown_drain_begun")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    configure_engine(settings)

    app = FastAPI(
        title="Human Safety Simulator API",
        version=settings.app_version,
        description=("Research-use decision-support API. Does not determine clinical safety."),
        lifespan=lifespan,
    )
    limiter = get_rate_limiter(
        enabled=settings.rate_limit_enabled,
        requests_per_minute=settings.rate_limit_requests_per_minute,
    )
    # Last added = outermost for BaseHTTPMiddleware; secure headers should wrap responses.
    app.add_middleware(SecureHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware, limiter=limiter)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(organizations.router)
    app.include_router(projects.router)
    app.include_router(candidates.router)
    app.include_router(experiments.router)
    app.include_router(ontology_mappings.router)
    app.include_router(simulations.router)
    app.include_router(evidence.router)
    app.include_router(analyses.router)
    app.include_router(runs.router)
    app.include_router(admin.router)
    app.include_router(copilot.router)

    if settings.app_env != "production" and settings.auth_mode == "OIDC":
        from hss_api.auth.fake_oidc import FakeOidcProvider

        issuer = (settings.oidc_issuer or "").rstrip("/")
        if issuer.endswith("/fake-oidc") or "/fake-oidc" in issuer:
            fake = FakeOidcProvider(
                issuer=issuer,
                client_id=settings.oidc_client_id or "hss-test",
                client_secret=settings.oidc_client_secret,
            )
            app.include_router(fake.build_router(), prefix="/fake-oidc")

    return app


app = create_app()
