from __future__ import annotations

import pytest
from pydantic import ValidationError

from hss_api.config import Settings, clear_settings_cache


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_MODE", "DEVELOPMENT")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    clear_settings_cache()
    settings = Settings()
    assert settings.app_env == "development"
    assert settings.dev_auth_enabled is True
    assert settings.auth_mode == "DEVELOPMENT"
    assert settings.log_level == "DEBUG"


def test_dev_auth_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_MODE", "DEVELOPMENT")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://hss:hss@localhost:5432/hss")
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    monkeypatch.setenv("STORAGE_S3_BUCKET", "hss-test")
    monkeypatch.setenv("TRANSCRIPTOMIC_INLINE_EXECUTE", "false")
    clear_settings_cache()
    with pytest.raises(ValidationError, match="AUTH_MODE|DEV_AUTH|OIDC"):
        Settings()


def test_production_rejects_static_token_legacy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    monkeypatch.setenv("AUTH_PROVIDER", "static_token")
    monkeypatch.setenv("AUTH_STATIC_TOKENS", '{"prod-token":"scientist@example.com"}')
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://hss:hss@localhost:5432/hss")
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    monkeypatch.setenv("STORAGE_S3_BUCKET", "hss-test")
    monkeypatch.setenv("TRANSCRIPTOMIC_INLINE_EXECUTE", "false")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    clear_settings_cache()
    with pytest.raises(ValidationError, match="static_token|OIDC|retired"):
        Settings()


def test_production_accepts_oidc_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    monkeypatch.setenv("AUTH_MODE", "OIDC")
    monkeypatch.setenv("OIDC_ISSUER", "https://idp.example.com")
    monkeypatch.setenv("OIDC_CLIENT_ID", "hss-prod")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "https://api.example.com/auth/oidc/callback")
    monkeypatch.setenv("OIDC_POST_LOGOUT_REDIRECT_URI", "https://app.example.com/login")
    monkeypatch.setenv("SESSION_SECRET", "production-session-secret-at-least-32-chars")
    monkeypatch.setenv("SECURE_COOKIES", "true")
    monkeypatch.setenv("CSRF_PROTECTION_READY", "true")
    monkeypatch.setenv("WEB_ORIGIN", "https://app.example.com")
    monkeypatch.setenv("ALLOWED_REDIRECT_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://hss:hss@localhost:5432/hss")
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    monkeypatch.setenv("STORAGE_S3_BUCKET", "hss-test")
    monkeypatch.setenv("TRANSCRIPTOMIC_INLINE_EXECUTE", "false")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    clear_settings_cache()
    settings = Settings()
    assert settings.auth_mode == "OIDC"
    assert settings.dev_auth_enabled is False


def test_auth0_env_maps_to_oidc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "OIDC")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    monkeypatch.setenv("AUTH0_DOMAIN", "dev-example.us.auth0.com")
    monkeypatch.setenv("AUTH0_CLIENT_ID", "auth0-client-id")
    monkeypatch.setenv("AUTH0_CLIENT_SECRET", "auth0-client-secret")
    # Empty strings override values from local .env (env vars beat env_file).
    monkeypatch.setenv("OIDC_ISSUER", "")
    monkeypatch.setenv("OIDC_CLIENT_ID", "")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "")
    monkeypatch.setenv("OIDC_POST_LOGOUT_REDIRECT_URI", "")
    monkeypatch.setenv("WEB_ORIGIN", "http://localhost:3000")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret-at-least-32-chars")
    monkeypatch.setenv("CSRF_PROTECTION_READY", "true")
    clear_settings_cache()
    settings = Settings()
    assert settings.oidc_issuer == "https://dev-example.us.auth0.com/"
    assert settings.oidc_client_id == "auth0-client-id"
    assert settings.oidc_client_secret == "auth0-client-secret"
    assert settings.oidc_redirect_uri == "http://localhost:8000/auth/oidc/callback"
    assert settings.oidc_post_logout_redirect_uri == "http://localhost:3000/login"


def test_invalid_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "DEVELOPMENT")
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    clear_settings_cache()
    with pytest.raises(ValidationError, match="LOG_LEVEL"):
        Settings()
