"""OIDC and session authentication routes (public /auth/*)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode, urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from hss_api.auth.crypto_utils import (
    decrypt_secret,
    encrypt_secret,
    generate_opaque_token,
    generate_pkce_pair,
    sha256_hex,
)
from hss_api.auth.deps import get_session_token_from_request, require_csrf_for_cookie_session
from hss_api.auth.identity import IdentityError, resolve_or_create_user_from_oidc
from hss_api.auth.invitations import InvitationError, InvitationService
from hss_api.auth.oidc_client import OidcClient, OidcError
from hss_api.auth.redirects import is_safe_return_to, normalize_return_to
from hss_api.auth.sessions import SessionError, SessionService
from hss_api.config import Settings, get_settings
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.models.auth_session import OidcLoginChallenge
from hss_api.models.enums import AuthMode, OrganizationRole
from hss_api.models.user import Organization, OrganizationMembership, User
from hss_api.repositories.audit import AuditRepository

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_CHALLENGE_TTL_SECONDS = 600
_COOKIE_PATH = "/"


def _aware(dt: datetime) -> datetime:
    """SQLite may return naive datetimes; normalize for comparison."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


# --- request / response models -------------------------------------------------


class AuthModeResponse(BaseModel):
    auth_mode: AuthMode
    development_banner: bool
    login_path: str | None


class OrganizationMembershipInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    organization_id: uuid.UUID
    organization_name: str
    role: OrganizationRole


class SessionUserInfo(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    email_verified: bool


class SessionInfoResponse(BaseModel):
    authenticated: bool
    auth_mode: AuthMode
    user: SessionUserInfo | None = None
    active_organization_id: uuid.UUID | None = None
    organizations: list[OrganizationMembershipInfo] = Field(default_factory=list)
    session_id: uuid.UUID | None = None


class SwitchOrganizationRequest(BaseModel):
    organization_id: uuid.UUID


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=8, max_length=512)


class AcceptInvitationResponse(BaseModel):
    organization_id: uuid.UUID
    role: OrganizationRole


class LogoutResponse(BaseModel):
    ok: bool = True
    end_session_url: str | None = None


# --- helpers -------------------------------------------------------------------


def _pack_challenge_secret(*, verifier: str, nonce: str, session_secret: str) -> str:
    """Encrypt PKCE verifier + nonce as a single JSON blob for OidcLoginChallenge."""
    payload = json.dumps({"verifier": verifier, "nonce": nonce}, separators=(",", ":"))
    return encrypt_secret(session_secret, payload)


def _unpack_challenge_secret(session_secret: str, encrypted: str) -> tuple[str, str]:
    """Return (verifier, nonce) from the encrypted challenge secret."""
    try:
        raw = decrypt_secret(session_secret, encrypted)
        data = json.loads(raw)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid login challenge",
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid login challenge",
        )
    verifier = data.get("verifier")
    nonce = data.get("nonce")
    if not isinstance(verifier, str) or not isinstance(nonce, str) or not verifier or not nonce:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid login challenge",
        )
    return verifier, nonce


def _oidc_client(settings: Settings) -> OidcClient:
    issuer = settings.oidc_issuer
    client_id = settings.oidc_client_id
    redirect_uri = settings.oidc_redirect_uri
    if not issuer or not client_id or not redirect_uri:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OIDC is not configured",
        )
    return OidcClient(
        issuer=issuer,
        client_id=client_id,
        client_secret=settings.oidc_client_secret,
        redirect_uri=redirect_uri,
        scopes=settings.oidc_scopes,
        audience=settings.oidc_audience,
        clock_skew_seconds=settings.oidc_clock_skew_seconds,
        jwks_cache_ttl_seconds=settings.oidc_jwks_cache_ttl_seconds,
    )


def _require_oidc_mode(settings: Settings) -> None:
    if settings.auth_mode != "OIDC":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OIDC authentication is not enabled",
        )


def _resolve_safe_return_to(return_to: str | None, settings: Settings) -> str:
    """Allowlist-checked return_to. Fail closed for invalid absolute URLs."""
    value = (return_to or "").strip()
    if not value:
        return "/"
    allowed = settings.allowed_redirect_origin_list()
    if value.startswith(("http://", "https://")):
        if not is_safe_return_to(
            value, allowed_origins=allowed, web_origin=settings.web_origin
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid return_to",
            )
        return value
    if not is_safe_return_to(value, allowed_origins=allowed, web_origin=settings.web_origin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid return_to",
        )
    return normalize_return_to(value, default="/")


def _absolute_web_redirect(return_to: str, web_origin: str) -> str:
    """Build a browser redirect Location on WEB_ORIGIN (or validated absolute)."""
    if return_to.startswith(("http://", "https://")):
        return return_to
    origin = web_origin.rstrip("/")
    path = return_to if return_to.startswith("/") else f"/{return_to}"
    return f"{origin}{path}"


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return None


def _session_service(db: Session, settings: Settings) -> SessionService:
    return SessionService(
        db,
        max_age_seconds=settings.session_max_age,
        idle_timeout_seconds=settings.session_idle_timeout,
    )


def _set_session_cookies(
    response: Response,
    *,
    settings: Settings,
    session_token: str,
    csrf_token: str,
) -> None:
    common: dict[str, Any] = {
        "max_age": settings.session_max_age,
        "path": _COOKIE_PATH,
        "secure": settings.secure_cookies,
        "samesite": "lax",
    }
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        httponly=True,
        **common,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        **common,
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path=_COOKIE_PATH,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path=_COOKIE_PATH,
        secure=settings.secure_cookies,
        httponly=False,
        samesite="lax",
    )


def _memberships_for_user(db: Session, user_id: uuid.UUID) -> list[OrganizationMembershipInfo]:
    rows = list(
        db.scalars(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.organization))
            .where(OrganizationMembership.user_id == user_id)
            .order_by(OrganizationMembership.created_at.asc())
        ).unique()
    )
    result: list[OrganizationMembershipInfo] = []
    for membership in rows:
        org = membership.organization
        if org is None:
            org = db.get(Organization, membership.organization_id)
        if org is None:
            continue
        result.append(
            OrganizationMembershipInfo(
                organization_id=membership.organization_id,
                organization_name=org.name,
                role=OrganizationRole(membership.role),
            )
        )
    return result


def _session_info_response(
    *,
    settings: Settings,
    user: User | None,
    session_row_id: uuid.UUID | None,
    active_organization_id: uuid.UUID | None,
    organizations: list[OrganizationMembershipInfo],
) -> SessionInfoResponse:
    if user is None:
        return SessionInfoResponse(
            authenticated=False,
            auth_mode=AuthMode(settings.auth_mode),
            user=None,
            active_organization_id=None,
            organizations=[],
            session_id=None,
        )
    return SessionInfoResponse(
        authenticated=True,
        auth_mode=AuthMode(settings.auth_mode),
        user=SessionUserInfo(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            email_verified=user.email_verified_at is not None,
        ),
        active_organization_id=active_organization_id,
        organizations=organizations,
        session_id=session_row_id,
    )


def _audit(
    db: Session,
    *,
    request: Request,
    actor_user_id: uuid.UUID | None,
    organization_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str,
    metadata: dict[str, object] | None = None,
) -> None:
    AuditRepository(db).record(
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        request_id=get_request_id(request),
        metadata=metadata,
    )


def _error_redirect(settings: Settings, *, reason: str) -> RedirectResponse:
    """Redirect browser to a safe web error landing; never include tokens."""
    query = urlencode({"auth_error": reason})
    location = f"{settings.web_origin.rstrip('/')}/login?{query}"
    return RedirectResponse(url=location, status_code=status.HTTP_302_FOUND)


def _build_end_session_url(settings: Settings) -> str | None:
    if not settings.oidc_post_logout_redirect_uri:
        return None
    try:
        client = _oidc_client(settings)
        disc = client.discovery()
    except (HTTPException, OidcError):
        return None
    if not disc.end_session_endpoint:
        return None
    params = {
        "client_id": settings.oidc_client_id or "",
        "post_logout_redirect_uri": settings.oidc_post_logout_redirect_uri,
    }
    return f"{disc.end_session_endpoint}?{urlencode(params)}"


def _pick_default_organization_id(
    memberships: list[OrganizationMembershipInfo],
) -> uuid.UUID | None:
    if not memberships:
        return None
    return memberships[0].organization_id


def _email_verified_claim(claims: dict[str, Any]) -> bool:
    value = claims.get("email_verified")
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return False


# --- routes --------------------------------------------------------------------


@router.get("/mode", response_model=AuthModeResponse)
def get_auth_mode(settings: Settings = Depends(get_settings)) -> AuthModeResponse:
    development_banner = settings.auth_mode == "DEVELOPMENT" or settings.dev_auth_enabled
    login_path: str | None = None
    if settings.auth_mode == "OIDC":
        login_path = "/auth/oidc/login"
    return AuthModeResponse(
        auth_mode=AuthMode(settings.auth_mode),
        development_banner=development_banner,
        login_path=login_path,
    )


@router.get("/session", response_model=SessionInfoResponse)
def get_session(
    request: Request,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SessionInfoResponse:
    if settings.auth_mode != "OIDC":
        return _session_info_response(
            settings=settings,
            user=None,
            session_row_id=None,
            active_organization_id=None,
            organizations=[],
        )

    token = get_session_token_from_request(request, settings)
    if not token:
        return _session_info_response(
            settings=settings,
            user=None,
            session_row_id=None,
            active_organization_id=None,
            organizations=[],
        )

    try:
        row, user = _session_service(db, settings).resolve(token)
    except SessionError:
        return _session_info_response(
            settings=settings,
            user=None,
            session_row_id=None,
            active_organization_id=None,
            organizations=[],
        )

    memberships = _memberships_for_user(db, user.id)
    active_org = row.active_organization_id
    if active_org is not None and not any(m.organization_id == active_org for m in memberships):
        active_org = None
        row.active_organization_id = None
        db.flush()
    if active_org is None and memberships:
        active_org = _pick_default_organization_id(memberships)
        if active_org is not None:
            row.active_organization_id = active_org
            db.flush()

    return _session_info_response(
        settings=settings,
        user=user,
        session_row_id=row.id,
        active_organization_id=active_org,
        organizations=memberships,
    )


@router.get("/oidc/login")
def oidc_login(
    request: Request,
    return_to: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    _require_oidc_mode(settings)
    safe_return = _resolve_safe_return_to(return_to, settings)

    state = generate_opaque_token(32)
    nonce = generate_opaque_token(32)
    verifier, challenge = generate_pkce_pair()
    now = datetime.now(UTC)

    encrypted = _pack_challenge_secret(
        verifier=verifier,
        nonce=nonce,
        session_secret=settings.session_secret,
    )
    row = OidcLoginChallenge(
        id=uuid.uuid4(),
        state_hash=sha256_hex(state),
        nonce_hash=sha256_hex(nonce),
        code_verifier_hash=sha256_hex(verifier),
        code_verifier_encrypted=encrypted,
        return_to=safe_return,
        expires_at=now + timedelta(seconds=LOGIN_CHALLENGE_TTL_SECONDS),
        consumed_at=None,
    )
    db.add(row)
    db.flush()

    _audit(
        db,
        request=request,
        actor_user_id=None,
        organization_id=None,
        action="auth.login_initiated",
        target_type="oidc_login_challenge",
        target_id=str(row.id),
        metadata={"return_to_host": urlparse(safe_return).netloc or "relative"},
    )

    try:
        authorize_url = _oidc_client(settings).build_authorize_url(
            state=state,
            nonce=nonce,
            code_challenge=challenge,
        )
    except OidcError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Identity provider unavailable",
        ) from exc

    return RedirectResponse(url=authorize_url, status_code=status.HTTP_302_FOUND)


@router.get("/oidc/callback")
def oidc_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    _require_oidc_mode(settings)

    if error:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_callback",
            target_id="idp_error",
            metadata={"reason": "idp_error", "error": error[:64]},
        )
        # Do not forward IdP error_description (may contain sensitive detail).
        _ = error_description
        return _error_redirect(settings, reason="idp_error")

    if not code or not state:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_callback",
            target_id="missing_params",
            metadata={"reason": "missing_code_or_state"},
        )
        return _error_redirect(settings, reason="invalid_callback")

    state_hash = sha256_hex(state)
    challenge = db.scalar(
        select(OidcLoginChallenge).where(OidcLoginChallenge.state_hash == state_hash)
    )
    now = datetime.now(UTC)
    if (
        challenge is None
        or challenge.consumed_at is not None
        or _aware(challenge.expires_at) <= now
    ):
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_callback",
            target_id="invalid_state",
            metadata={"reason": "invalid_or_replayed_state"},
        )
        return _error_redirect(settings, reason="invalid_state")

    # Single-use: consume before network I/O so replays cannot succeed.
    challenge.consumed_at = now
    db.flush()

    try:
        verifier, nonce = _unpack_challenge_secret(
            settings.session_secret, challenge.code_verifier_encrypted
        )
    except HTTPException:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_login_challenge",
            target_id=str(challenge.id),
            metadata={"reason": "challenge_decrypt_failed"},
        )
        return _error_redirect(settings, reason="invalid_challenge")

    if sha256_hex(verifier) != challenge.code_verifier_hash:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_login_challenge",
            target_id=str(challenge.id),
            metadata={"reason": "verifier_mismatch"},
        )
        return _error_redirect(settings, reason="invalid_challenge")
    if sha256_hex(nonce) != challenge.nonce_hash:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_login_challenge",
            target_id=str(challenge.id),
            metadata={"reason": "nonce_mismatch"},
        )
        return _error_redirect(settings, reason="invalid_challenge")

    client = _oidc_client(settings)
    try:
        token_payload = client.exchange_code(code=code, code_verifier=verifier)
        id_token = token_payload.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise OidcError("Token response missing id_token")
        claims = client.validate_id_token(id_token, nonce=nonce)
    except OidcError:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_callback",
            target_id=str(challenge.id),
            metadata={"reason": "token_exchange_or_validation_failed"},
        )
        return _error_redirect(settings, reason="authentication_failed")

    issuer = str(claims.get("iss") or settings.oidc_issuer or "").rstrip("/")
    subject = str(claims.get("sub") or "")
    if not issuer or not subject:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_callback",
            target_id=str(challenge.id),
            metadata={"reason": "missing_iss_or_sub"},
        )
        return _error_redirect(settings, reason="authentication_failed")

    email_raw = claims.get("email")
    email = email_raw.strip() if isinstance(email_raw, str) else None
    display_name_raw = claims.get("name") or claims.get("preferred_username")
    display_name = display_name_raw.strip() if isinstance(display_name_raw, str) else None
    email_verified = _email_verified_claim(claims)
    provider_session_id = claims.get("sid")
    provider_sid = str(provider_session_id) if provider_session_id else None

    try:
        user, _identity, created = resolve_or_create_user_from_oidc(
            db,
            issuer=issuer,
            subject=subject,
            email=email,
            email_verified=email_verified,
            display_name=display_name,
            claims=claims,
        )
    except IdentityError as exc:
        _audit(
            db,
            request=request,
            actor_user_id=None,
            organization_id=None,
            action="auth.login_failed",
            target_type="oidc_identity",
            target_id=subject[:64],
            metadata={"reason": "identity_resolution_failed", "status": exc.status_code},
        )
        return _error_redirect(settings, reason="identity_rejected")

    memberships = _memberships_for_user(db, user.id)
    active_org = _pick_default_organization_id(memberships)

    try:
        session_row, raw_session, raw_csrf = _session_service(db, settings).create_session(
            user=user,
            provider_issuer=issuer,
            provider_subject=subject,
            provider_session_id=provider_sid,
            active_organization_id=active_org,
            user_agent=request.headers.get("user-agent"),
            client_ip=_client_ip(request),
        )
    except Exception:
        _audit(
            db,
            request=request,
            actor_user_id=user.id,
            organization_id=active_org,
            action="auth.login_failed",
            target_type="user_session",
            target_id=str(user.id),
            metadata={"reason": "session_create_failed"},
        )
        return _error_redirect(settings, reason="session_failed")

    # Validate stored return_to again (defense in depth) before redirect.
    try:
        safe_return = _resolve_safe_return_to(challenge.return_to, settings)
    except HTTPException:
        safe_return = "/"

    destination = _absolute_web_redirect(safe_return, settings.web_origin)

    _audit(
        db,
        request=request,
        actor_user_id=user.id,
        organization_id=active_org,
        action="auth.login_succeeded",
        target_type="user",
        target_id=str(user.id),
        metadata={
            "session_id": str(session_row.id),
            "identity_created": created,
            "has_membership": bool(memberships),
        },
    )

    response = RedirectResponse(url=destination, status_code=status.HTTP_302_FOUND)
    _set_session_cookies(
        response,
        settings=settings,
        session_token=raw_session,
        csrf_token=raw_csrf,
    )
    return response


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf_for_cookie_session),
) -> LogoutResponse:
    token = get_session_token_from_request(request, settings)
    actor_user_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    if settings.auth_mode == "OIDC" and token:
        try:
            row, user = _session_service(db, settings).resolve(token)
            actor_user_id = user.id
            organization_id = row.active_organization_id
        except SessionError:
            pass
        _session_service(db, settings).revoke(token)

    _clear_session_cookies(response, settings)

    end_session_url: str | None = None
    if settings.auth_mode == "OIDC":
        end_session_url = _build_end_session_url(settings)

    _audit(
        db,
        request=request,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        action="auth.logout",
        target_type="user_session",
        target_id=str(actor_user_id) if actor_user_id else "anonymous",
        metadata={"idp_end_session": end_session_url is not None},
    )
    return LogoutResponse(ok=True, end_session_url=end_session_url)


@router.post("/organization", response_model=SessionInfoResponse)
def switch_organization(
    payload: SwitchOrganizationRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf_for_cookie_session),
) -> SessionInfoResponse:
    _require_oidc_mode(settings)

    token = get_session_token_from_request(request, settings)
    try:
        row, user = _session_service(db, settings).resolve(token)
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == payload.organization_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of the requested organization",
        )

    previous = row.active_organization_id
    _session_service(db, settings).set_active_organization(row, payload.organization_id)

    _audit(
        db,
        request=request,
        actor_user_id=user.id,
        organization_id=payload.organization_id,
        action="auth.organization_switched",
        target_type="organization",
        target_id=str(payload.organization_id),
        metadata={
            "previous_organization_id": str(previous) if previous else None,
        },
    )

    return _session_info_response(
        settings=settings,
        user=user,
        session_row_id=row.id,
        active_organization_id=payload.organization_id,
        organizations=_memberships_for_user(db, user.id),
    )


@router.post(
    "/invitations/accept",
    response_model=AcceptInvitationResponse,
    status_code=status.HTTP_200_OK,
)
def accept_invitation(
    payload: AcceptInvitationRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf_for_cookie_session),
) -> AcceptInvitationResponse:
    _require_oidc_mode(settings)

    token = get_session_token_from_request(request, settings)
    try:
        row, user = _session_service(db, settings).resolve(token)
    except SessionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    try:
        membership = InvitationService(db).accept(raw_token=payload.token, user=user)
    except InvitationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if row.active_organization_id is None:
        _session_service(db, settings).set_active_organization(
            row, membership.organization_id
        )

    _audit(
        db,
        request=request,
        actor_user_id=user.id,
        organization_id=membership.organization_id,
        action="auth.invitation_accepted",
        target_type="organization",
        target_id=str(membership.organization_id),
        metadata={"role": membership.role},
    )

    return AcceptInvitationResponse(
        organization_id=membership.organization_id,
        role=OrganizationRole(membership.role),
    )
