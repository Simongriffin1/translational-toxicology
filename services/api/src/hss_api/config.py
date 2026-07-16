"""Environment configuration validated via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Avoid importing hss_api.models (circular via db.session → config).
AuthModeName = Literal["DEVELOPMENT", "OIDC", "DISABLED_FOR_TESTS"]


class Settings(BaseSettings):
    """Runtime settings mirroring `.env.example`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_env: Literal["development", "test", "staging", "production"] = Field(
        default="development",
        alias="APP_ENV",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    web_origin: str = Field(default="http://localhost:3000", alias="WEB_ORIGIN")

    database_url: str = Field(
        default="postgresql+psycopg://hss:hss@localhost:5432/hss",
        alias="DATABASE_URL",
    )

    # AUTH_MODE is canonical. AUTH_PROVIDER is legacy and mapped once at load.
    auth_mode: AuthModeName = Field(default="DEVELOPMENT", alias="AUTH_MODE")
    auth_provider_legacy: str | None = Field(default=None, alias="AUTH_PROVIDER")

    dev_auth_enabled: bool = Field(default=False, alias="DEV_AUTH_ENABLED")
    dev_auth_default_user_email: str = Field(
        default="scientist@example.com",
        alias="DEV_AUTH_DEFAULT_USER_EMAIL",
    )

    # Legacy static interactive tokens — disabled by default; refused in production.
    legacy_static_service_token_enabled: bool = Field(
        default=False,
        alias="LEGACY_STATIC_SERVICE_TOKEN_ENABLED",
    )
    legacy_static_service_tokens: str | None = Field(
        default=None,
        alias="LEGACY_STATIC_SERVICE_TOKENS",
        description="Non-interactive migration only. JSON token→email. Refused in production.",
    )
    # Backward-compatible alias during migration window (non-prod).
    auth_static_tokens: str | None = Field(default=None, alias="AUTH_STATIC_TOKENS")

    oidc_issuer: str | None = Field(default=None, alias="OIDC_ISSUER")
    oidc_client_id: str | None = Field(default=None, alias="OIDC_CLIENT_ID")
    oidc_client_secret: str | None = Field(default=None, alias="OIDC_CLIENT_SECRET")
    # Auth0 MCP onboarding writes AUTH0_* keys; map them into OIDC when unset.
    auth0_domain: str | None = Field(default=None, alias="AUTH0_DOMAIN")
    auth0_client_id: str | None = Field(default=None, alias="AUTH0_CLIENT_ID")
    auth0_client_secret: str | None = Field(default=None, alias="AUTH0_CLIENT_SECRET")
    oidc_redirect_uri: str | None = Field(default=None, alias="OIDC_REDIRECT_URI")
    oidc_post_logout_redirect_uri: str | None = Field(
        default=None, alias="OIDC_POST_LOGOUT_REDIRECT_URI"
    )
    oidc_scopes: str = Field(default="openid profile email", alias="OIDC_SCOPES")
    oidc_audience: str | None = Field(default=None, alias="OIDC_AUDIENCE")
    oidc_clock_skew_seconds: int = Field(default=120, alias="OIDC_CLOCK_SKEW_SECONDS")
    oidc_jwks_cache_ttl_seconds: int = Field(default=900, alias="OIDC_JWKS_CACHE_TTL_SECONDS")
    oidc_disable_issuer_validation: bool = Field(
        default=False, alias="OIDC_DISABLE_ISSUER_VALIDATION"
    )
    oidc_disable_audience_validation: bool = Field(
        default=False, alias="OIDC_DISABLE_AUDIENCE_VALIDATION"
    )

    session_secret: str = Field(default="dev-only-session-secret-change-me", alias="SESSION_SECRET")
    session_cookie_name: str = Field(default="hss_session", alias="SESSION_COOKIE_NAME")
    session_max_age: int = Field(default=28800, alias="SESSION_MAX_AGE")
    session_idle_timeout: int = Field(default=3600, alias="SESSION_IDLE_TIMEOUT")
    secure_cookies: bool = Field(default=False, alias="SECURE_COOKIES")
    allowed_redirect_origins: str = Field(
        default="http://localhost:3000",
        alias="ALLOWED_REDIRECT_ORIGINS",
    )
    auth_debug_logging: bool = Field(default=False, alias="AUTH_DEBUG_LOGGING")

    csrf_cookie_name: str = Field(default="hss_csrf", alias="CSRF_COOKIE_NAME")
    csrf_header_name: str = Field(default="X-CSRF-Token", alias="CSRF_HEADER_NAME")

    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    git_sha: str = Field(default="dev", alias="GIT_SHA")

    storage_backend: Literal["filesystem", "s3"] = Field(
        default="filesystem",
        alias="STORAGE_BACKEND",
    )
    storage_local_path: str = Field(default="./.data/storage", alias="STORAGE_LOCAL_PATH")
    storage_s3_bucket: str | None = Field(default=None, alias="STORAGE_S3_BUCKET")
    storage_s3_region: str | None = Field(default=None, alias="STORAGE_S3_REGION")

    transcriptomic_generation_enabled: bool = Field(
        default=False,
        alias="TRANSCRIPTOMIC_GENERATION_ENABLED",
    )
    transcriptomic_generation_mode: Literal["disabled", "mock", "live"] = Field(
        default="disabled",
        alias="TRANSCRIPTOMIC_GENERATION_MODE",
    )
    synthesize_api_key: str | None = Field(default=None, alias="SYNTHESIZE_API_KEY")
    synthbio_api_key: str | None = Field(default=None, alias="SYNTHBIO_API_KEY")
    synthesize_timeout_seconds: int = Field(default=900, alias="SYNTHESIZE_TIMEOUT_SECONDS")
    synthesize_max_retries: int = Field(default=2, alias="SYNTHESIZE_MAX_RETRIES")
    transcriptomic_mock_delay_seconds: float = Field(
        default=0.0,
        alias="TRANSCRIPTOMIC_MOCK_DELAY_SECONDS",
    )
    transcriptomic_inline_execute: bool = Field(
        default=True,
        alias="TRANSCRIPTOMIC_INLINE_EXECUTE",
    )
    analysis_pipeline_inline_execute: bool = Field(
        default=True,
        alias="ANALYSIS_PIPELINE_INLINE_EXECUTE",
    )

    demo_seed_enabled: bool = Field(default=False, alias="DEMO_SEED_ENABLED")

    llm_data_use_approved: bool = Field(default=False, alias="LLM_DATA_USE_APPROVED")
    llm_enabled: bool = Field(default=False, alias="LLM_ENABLED")
    llm_mode: Literal["disabled", "mock", "live"] = Field(
        default="disabled",
        alias="LLM_MODE",
    )
    llm_api_key: str | None = Field(default=None, alias="LLM_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    llm_base_url: str = Field(default="https://api.openai.com/v1", alias="LLM_BASE_URL")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_timeout_seconds: float = Field(default=60.0, alias="LLM_TIMEOUT_SECONDS")
    llm_max_retries: int = Field(default=2, alias="LLM_MAX_RETRIES")
    llm_mock_seed: int = Field(default=0, alias="LLM_MOCK_SEED")

    rate_limit_enabled: bool = Field(default=True, alias="RATE_LIMIT_ENABLED")
    rate_limit_requests_per_minute: int = Field(
        default=120,
        alias="RATE_LIMIT_REQUESTS_PER_MINUTE",
    )
    csrf_protection_ready: bool = Field(
        default=False,
        alias="CSRF_PROTECTION_READY",
        description="Must be true in production when AUTH_MODE=OIDC (cookie sessions).",
    )

    metrics_backend: Literal["noop", "prometheus"] = Field(
        default="noop",
        alias="METRICS_BACKEND",
    )
    error_tracking_backend: Literal["noop", "sentry"] = Field(
        default="noop",
        alias="ERROR_TRACKING_BACKEND",
    )
    sentry_dsn: str | None = Field(default=None, alias="SENTRY_DSN")
    graceful_shutdown_timeout_seconds: int = Field(
        default=30,
        alias="GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS",
    )

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be of {sorted(allowed)}")
        return normalized

    @field_validator("auth_mode", mode="before")
    @classmethod
    def coerce_auth_mode(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    def allowed_redirect_origin_list(self) -> list[str]:
        return [p.strip() for p in self.allowed_redirect_origins.split(",") if p.strip()]

    def resolved_legacy_static_tokens_json(self) -> str | None:
        return self.legacy_static_service_tokens or self.auth_static_tokens

    @model_validator(mode="after")
    def map_auth0_credentials_to_oidc(self) -> Settings:
        """Map Auth0 MCP onboarding env keys into canonical OIDC settings."""
        if not self.oidc_issuer and self.auth0_domain:
            domain = self.auth0_domain.strip().rstrip("/")
            if domain.startswith("https://") or domain.startswith("http://"):
                issuer = domain.rstrip("/")
            else:
                issuer = f"https://{domain}"
            object.__setattr__(self, "oidc_issuer", f"{issuer}/")
        if not self.oidc_client_id and self.auth0_client_id:
            object.__setattr__(self, "oidc_client_id", self.auth0_client_id.strip())
        if not self.oidc_client_secret and self.auth0_client_secret:
            object.__setattr__(self, "oidc_client_secret", self.auth0_client_secret)
        # Local Auth0 MCP onboarding defaults when issuer is present but URIs omitted.
        if self.oidc_issuer and not self.oidc_redirect_uri:
            object.__setattr__(
                self,
                "oidc_redirect_uri",
                "http://localhost:8000/auth/oidc/callback",
            )
        if self.oidc_issuer and not self.oidc_post_logout_redirect_uri:
            object.__setattr__(
                self,
                "oidc_post_logout_redirect_uri",
                f"{self.web_origin.rstrip('/')}/login",
            )
        return self

    @model_validator(mode="after")
    def map_legacy_auth_provider(self) -> Settings:
        """Map deprecated AUTH_PROVIDER when AUTH_MODE was left at default oddly.

        If AUTH_PROVIDER=static_token is set, refuse silently mapping into production —
        surface an explicit error. For development/test, map to DEVELOPMENT and leave
        legacy static flag off unless explicitly enabled.
        """
        legacy = (self.auth_provider_legacy or "").strip().lower()
        if not legacy:
            return self
        if legacy == "development":
            if self.auth_mode == "DEVELOPMENT":
                object.__setattr__(self, "dev_auth_enabled", self.dev_auth_enabled or True)
            return self
        if legacy == "static_token":
            raise ValueError(
                "AUTH_PROVIDER=static_token is retired for interactive authentication. "
                "Use AUTH_MODE=OIDC for staging/production. "
                "LEGACY_STATIC_SERVICE_TOKEN_ENABLED is non-production only and refused "
                "when APP_ENV=production."
            )
        if legacy == "oidc":
            object.__setattr__(self, "auth_mode", "OIDC")
            return self
        raise ValueError(f"Unknown AUTH_PROVIDER={legacy!r}; use AUTH_MODE instead")

    @model_validator(mode="after")
    def reject_insecure_production(self) -> Settings:
        """Fail-closed production guards."""
        if self.app_env != "production":
            # Still refuse disabling issuer/audience validation outside deliberate test?
            # Allow in non-prod for fake provider flexibility only if AUTH_MODE=OIDC tests.
            return self

        errors: list[str] = []
        if self.auth_mode == "DEVELOPMENT" or self.dev_auth_enabled:
            errors.append(
                "Production requires AUTH_MODE=OIDC and DEV_AUTH_ENABLED=false "
                "(development authentication refused)"
            )
        if self.auth_mode == "DISABLED_FOR_TESTS":
            errors.append("AUTH_MODE=DISABLED_FOR_TESTS is refused in production")
        if self.legacy_static_service_token_enabled or self.resolved_legacy_static_tokens_json():
            errors.append(
                "Legacy static service tokens are refused in production "
                "(interactive static tokens removed; use OIDC)"
            )
        if self.auth_mode != "OIDC":
            errors.append("Production requires AUTH_MODE=OIDC")
        if not self.oidc_issuer:
            errors.append("OIDC_ISSUER is required when AUTH_MODE=OIDC in production")
        if not self.oidc_client_id:
            errors.append("OIDC_CLIENT_ID is required when AUTH_MODE=OIDC in production")
        if not self.oidc_redirect_uri:
            errors.append("OIDC_REDIRECT_URI is required when AUTH_MODE=OIDC in production")
        elif not self.oidc_redirect_uri.startswith("https://"):
            errors.append("OIDC_REDIRECT_URI must use https in production")
        if self.oidc_disable_issuer_validation or self.oidc_disable_audience_validation:
            errors.append("OIDC issuer/audience validation must not be disabled in production")
        if len(self.session_secret) < 32 or self.session_secret.startswith("dev-only"):
            errors.append("SESSION_SECRET must be strong (≥32 chars, non-default) in production")
        if not self.secure_cookies:
            errors.append("SECURE_COOKIES must be true in production")
        if not self.csrf_protection_ready:
            errors.append("CSRF_PROTECTION_READY must be true when using OIDC cookie sessions")
        if self.auth_debug_logging:
            errors.append("AUTH_DEBUG_LOGGING is refused in production")
        if not self.web_origin.startswith("https://"):
            errors.append("WEB_ORIGIN must use https in production")
        if self.log_level == "DEBUG":
            errors.append("LOG_LEVEL=DEBUG is refused in production")
        if self.storage_backend == "filesystem":
            errors.append(
                "STORAGE_BACKEND=filesystem is refused in production "
                "(use s3-compatible object storage)"
            )
        if self.storage_backend == "s3" and not self.storage_s3_bucket:
            errors.append("STORAGE_S3_BUCKET is required when STORAGE_BACKEND=s3")
        if (
            self.transcriptomic_generation_enabled
            and self.transcriptomic_generation_mode == "mock"
        ):
            errors.append(
                "TRANSCRIPTOMIC_GENERATION_MODE=mock is refused in production "
                "(unintended mock provider)"
            )
        if self.transcriptomic_inline_execute:
            errors.append("TRANSCRIPTOMIC_INLINE_EXECUTE must be false in production")
        if self.llm_enabled and not self.llm_data_use_approved:
            errors.append(
                "LLM_ENABLED requires LLM_DATA_USE_APPROVED=true "
                "(explicit data-use approval)"
            )
        if self.llm_enabled and self.llm_mode == "mock":
            errors.append(
                "LLM_MODE=mock is refused in production (unintended mock provider)"
            )
        if self.demo_seed_enabled:
            errors.append(
                "DEMO_SEED_ENABLED must be false in production by default "
                "(refuse accidental fictional seed activation)"
            )
        if self.error_tracking_backend == "sentry" and not self.sentry_dsn:
            errors.append("SENTRY_DSN required when ERROR_TRACKING_BACKEND=sentry")
        if "sqlite" in self.database_url.lower():
            errors.append("sqlite DATABASE_URL is refused in production")
        if errors:
            raise ValueError("; ".join(errors))
        return self

    @model_validator(mode="after")
    def validate_oidc_mode_requirements(self) -> Settings:
        if self.auth_mode == "OIDC" and self.app_env != "production":
            missing: list[str] = []
            if not self.oidc_issuer:
                missing.append("OIDC_ISSUER")
            if not self.oidc_client_id:
                missing.append("OIDC_CLIENT_ID")
            if not self.oidc_redirect_uri:
                missing.append("OIDC_REDIRECT_URI")
            if missing:
                raise ValueError("AUTH_MODE=OIDC requires " + ", ".join(missing))
        if self.legacy_static_service_token_enabled and self.app_env == "staging":
            if not self.resolved_legacy_static_tokens_json():
                raise ValueError(
                    "LEGACY_STATIC_SERVICE_TOKENS required when "
                    "LEGACY_STATIC_SERVICE_TOKEN_ENABLED=true"
                )
        return self

    @model_validator(mode="after")
    def fail_closed_live_without_credentials(self) -> Settings:
        if (
            self.transcriptomic_generation_enabled
            and self.transcriptomic_generation_mode == "live"
            and not (self.synthesize_api_key or self.synthbio_api_key)
        ):
            raise ValueError(
                "TRANSCRIPTOMIC_GENERATION_MODE=live requires SYNTHESIZE_API_KEY "
                "(official name; SYNTHBIO_API_KEY accepted as alias). Fail-closed."
            )
        if self.llm_enabled and self.llm_mode == "live" and not (
            self.llm_api_key or self.openai_api_key
        ):
            raise ValueError(
                "LLM_MODE=live requires LLM_API_KEY "
                "(OPENAI_API_KEY accepted as alias). Fail-closed; no mock fallback."
            )
        return self

    def resolved_synthesize_api_key(self) -> str | None:
        return self.synthesize_api_key or self.synthbio_api_key

    def transcriptomic_mode_label(self) -> str:
        if not self.transcriptomic_generation_enabled:
            return "disabled"
        return self.transcriptomic_generation_mode

    def resolved_llm_api_key(self) -> str | None:
        return self.llm_api_key or self.openai_api_key

    def llm_mode_label(self) -> str:
        if not self.llm_enabled:
            return "disabled"
        return self.llm_mode

    def validate_for_startup(self) -> None:
        """Explicit startup hook used by API/worker (re-runs production refuse rules)."""
        if self.app_env == "production":
            type(self).model_validate(self.model_dump(by_alias=False))


@lru_cache
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
