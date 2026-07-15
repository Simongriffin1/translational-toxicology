"""Security regression tests (Phase 14 + OIDC phase)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from hss_api.config import Settings, clear_settings_cache
from hss_api.logging import redact_processor
from hss_api.middleware.rate_limit import reset_rate_limiter
from hss_api.services.deletion import DefaultDeletionWorkflow, DeletionRequest, now_utc


def _oidc_prod_base() -> dict[str, str]:
    return {
        "APP_ENV": "production",
        "DEV_AUTH_ENABLED": "false",
        "AUTH_MODE": "OIDC",
        "OIDC_ISSUER": "https://idp.example.com",
        "OIDC_CLIENT_ID": "hss-prod",
        "OIDC_REDIRECT_URI": "https://api.example.com/auth/oidc/callback",
        "SESSION_SECRET": "production-session-secret-at-least-32-chars!!",
        "SECURE_COOKIES": "true",
        "CSRF_PROTECTION_READY": "true",
        "WEB_ORIGIN": "https://app.example.com",
        "ALLOWED_REDIRECT_ORIGINS": "https://app.example.com",
        "STORAGE_BACKEND": "s3",
        "STORAGE_S3_BUCKET": "hss",
        "DATABASE_URL": "postgresql+psycopg://hss:hss@db/hss",
        "TRANSCRIPTOMIC_INLINE_EXECUTE": "false",
        "LOG_LEVEL": "INFO",
    }


def test_production_config_matrix_refuses_insecure_combos() -> None:
    clear_settings_cache()
    base = _oidc_prod_base()
    Settings(**base)

    bad_cases = [
        {**base, "DEV_AUTH_ENABLED": "true", "AUTH_MODE": "DEVELOPMENT"},
        {**base, "AUTH_MODE": "DEVELOPMENT"},
        {**base, "AUTH_MODE": "DISABLED_FOR_TESTS"},
        {**base, "LEGACY_STATIC_SERVICE_TOKEN_ENABLED": "true", "LEGACY_STATIC_SERVICE_TOKENS": '{"t":"a@b.c"}'},
        {**base, "SECURE_COOKIES": "false"},
        {**base, "CSRF_PROTECTION_READY": "false"},
        {**base, "SESSION_SECRET": "short"},
        {**base, "OIDC_ISSUER": ""},
        {**base, "AUTH_DEBUG_LOGGING": "true"},
        {**base, "OIDC_DISABLE_ISSUER_VALIDATION": "true"},
        {**base, "LOG_LEVEL": "DEBUG"},
        {**base, "STORAGE_BACKEND": "filesystem", "STORAGE_S3_BUCKET": ""},
        {**base, "DATABASE_URL": "sqlite+pysqlite:///./x.db"},
        {**base, "DEMO_SEED_ENABLED": "true"},
        {**base, "LLM_ENABLED": "true", "LLM_DATA_USE_APPROVED": "false"},
        {
            **base,
            "TRANSCRIPTOMIC_GENERATION_ENABLED": "true",
            "TRANSCRIPTOMIC_GENERATION_MODE": "mock",
        },
        {
            "APP_ENV": "production",
            "AUTH_PROVIDER": "static_token",
            "AUTH_STATIC_TOKENS": '{"tok":"scientist@example.com"}',
            "DEV_AUTH_ENABLED": "false",
            "STORAGE_BACKEND": "s3",
            "STORAGE_S3_BUCKET": "hss",
            "DATABASE_URL": "postgresql+psycopg://hss:hss@db/hss",
            "TRANSCRIPTOMIC_INLINE_EXECUTE": "false",
            "LOG_LEVEL": "INFO",
        },
    ]
    for case in bad_cases:
        clear_settings_cache()
        with pytest.raises(ValidationError):
            Settings(**{k: v for k, v in case.items() if v is not None and v != ""})


def test_log_redaction_masks_bearer_and_keys() -> None:
    out = redact_processor(
        None,
        "info",
        {"authorization": "Bearer super-secret", "note": "ok", "synthesize_api_key": "x"},
    )
    assert out["authorization"] == "[REDACTED]"
    assert out["synthesize_api_key"] == "[REDACTED]"
    assert out["note"] == "ok"


def test_deletion_workflow_soft_delete_first() -> None:
    from uuid import uuid4

    wf = DefaultDeletionWorkflow()
    decision = wf.request_project_deletion(
        session=None,  # type: ignore[arg-type]
        project_id=uuid4(),
        request=DeletionRequest(
            organization_id=uuid4(),
            requested_by=uuid4(),
            reason="test",
            requested_at=now_utc(),
        ),
    )
    assert decision.may_delete is False
    art = wf.request_artifact_hard_delete(
        created_at=now_utc(),
        immutable=True,
        soft_deleted=False,
    )
    assert art.may_delete is False


def test_secure_headers_middleware(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("AUTH_MODE", "DEVELOPMENT")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'sec.db'}")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    clear_settings_cache()
    reset_rate_limiter()
    from fastapi.testclient import TestClient

    from hss_api.db.session import reset_engine_state
    from hss_api.main import create_app

    reset_engine_state()
    client = TestClient(create_app())
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "X-Content-Type-Options" in response.headers
