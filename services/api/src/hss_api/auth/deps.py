"""FastAPI dependencies for authentication."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.crypto_utils import constant_time_equals, sha256_hex
from hss_api.auth.development import DevelopmentAuthProvider
from hss_api.auth.port import AuthError, AuthenticatedPrincipal, AuthPort
from hss_api.auth.sessions import SessionError, SessionService
from hss_api.auth.static_token import LegacyStaticServiceTokenProvider
from hss_api.config import Settings, get_settings
from hss_api.db.session import get_db
from hss_api.models.enums import OrganizationRole, UserStatus
from hss_api.models.user import OrganizationMembership, User


def get_session_token_from_request(request: Request, settings: Settings) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def require_csrf_for_cookie_session(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Double-submit CSRF for cookie-authenticated mutating requests."""
    if settings.auth_mode != "OIDC":
        return
    if not settings.csrf_protection_ready and settings.app_env == "production":
        raise HTTPException(status_code=500, detail="CSRF protection not ready")
    if not request.cookies.get(settings.session_cookie_name):
        return
    header = request.headers.get(settings.csrf_header_name)
    cookie = request.cookies.get(settings.csrf_cookie_name)
    if not header or not cookie or not constant_time_equals(header, cookie):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def get_auth_provider(
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_db),
) -> AuthPort | None:
    """Legacy bearer providers (development / optional non-prod static service tokens)."""
    if (
        settings.legacy_static_service_token_enabled
        and settings.app_env != "production"
        and settings.resolved_legacy_static_tokens_json()
    ):
        try:
            return LegacyStaticServiceTokenProvider.from_json(
                settings.resolved_legacy_static_tokens_json() or "",
                session,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    if settings.auth_mode == "DEVELOPMENT":
        if settings.app_env == "production":
            raise HTTPException(status_code=500, detail="Development auth refused in production")
        if not settings.dev_auth_enabled:
            raise HTTPException(status_code=500, detail="Authentication provider is not enabled")
        try:
            return DevelopmentAuthProvider(
                app_env=settings.app_env,
                enabled=settings.dev_auth_enabled,
                session=session,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return None


def _principal_from_oidc_session(
    request: Request,
    settings: Settings,
    db: Session,
    organization_id_header: str | None,
) -> AuthenticatedPrincipal:
    token = get_session_token_from_request(request, settings)
    try:
        row, user = SessionService(
            db,
            max_age_seconds=settings.session_max_age,
            idle_timeout_seconds=settings.session_idle_timeout,
        ).resolve(token)
    except SessionError as exc:
        raise AuthError(exc.message, status_code=exc.status_code) from exc

    if user.status != UserStatus.ACTIVE.value:
        raise AuthError("User is not active", status_code=403)

    org_id = None
    if organization_id_header and organization_id_header.strip():
        import uuid

        try:
            org_id = uuid.UUID(organization_id_header.strip())
        except ValueError as exc:
            raise AuthError("X-Organization-Id must be a valid UUID") from exc
    elif row.active_organization_id is not None:
        org_id = row.active_organization_id
    else:
        raise AuthError("Organization context required", status_code=403)

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == org_id,
        )
    )
    if membership is None:
        raise AuthError("Not a member of the requested organization", status_code=403)

    if row.active_organization_id != org_id:
        row.active_organization_id = org_id
        db.flush()

    return AuthenticatedPrincipal(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        organization_id=org_id,
        role=OrganizationRole(membership.role),
        auth_provider="oidc",
        session_id=row.id,
    )


def get_current_principal(
    request: Request,
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
) -> AuthenticatedPrincipal:
    if settings.auth_mode == "DISABLED_FOR_TESTS":
        raise HTTPException(
            status_code=500,
            detail="AUTH_MODE=DISABLED_FOR_TESTS cannot authenticate HTTP requests",
        )

    if settings.auth_mode == "OIDC":
        # Prefer session cookie; optionally allow legacy static only if non-prod flag set
        # and Authorization present without using interactive static tokens in production.
        if request.cookies.get(settings.session_cookie_name):
            try:
                return _principal_from_oidc_session(
                    request, settings, session, x_organization_id
                )
            except AuthError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        provider = get_auth_provider(settings=settings, session=session)
        if provider is not None and authorization:
            try:
                return provider.authenticate(
                    authorization_header=authorization,
                    organization_id_header=x_organization_id,
                    default_email=None,
                )
            except AuthError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        raise HTTPException(status_code=401, detail="Not authenticated")

    provider = get_auth_provider(settings=settings, session=session)
    if provider is None:
        raise HTTPException(status_code=500, detail="No authentication provider configured")
    try:
        return provider.authenticate(
            authorization_header=authorization,
            organization_id_header=x_organization_id,
            default_email=settings.dev_auth_default_user_email,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def get_current_user_optional(
    request: Request,
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_db),
) -> User | None:
    if settings.auth_mode != "OIDC":
        return None
    token = get_session_token_from_request(request, settings)
    if not token:
        return None
    try:
        _row, user = SessionService(
            session,
            max_age_seconds=settings.session_max_age,
            idle_timeout_seconds=settings.session_idle_timeout,
        ).resolve(token)
        return user
    except SessionError:
        return None


# Silence unused import warning helpers used by invite CSRF hashing if needed later
def _csrf_hash(token: str) -> str:
    return sha256_hex(token)
