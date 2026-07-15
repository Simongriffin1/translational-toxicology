"""Development-only authentication provider (deterministic, labeled)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.port import AuthError, AuthenticatedPrincipal
from hss_api.models import OrganizationMembership, User
from hss_api.models.enums import OrganizationRole

DEV_AUTH_PROVIDER_NAME = "development"
DEV_BEARER_PREFIX = "Bearer dev:"


class DevelopmentAuthProvider:
    """Deterministic development auth.

    MUST NOT be constructed or used when APP_ENV=production.
    Identity is selected via `Authorization: Bearer dev:<email>` or the configured
    default email. Organization context is required via `X-Organization-Id`.
    """

    provider_name = DEV_AUTH_PROVIDER_NAME

    def __init__(self, *, app_env: str, enabled: bool, session: Session) -> None:
        if app_env == "production":
            raise RuntimeError(
                "DevelopmentAuthProvider refuses to initialize when APP_ENV=production"
            )
        if not enabled:
            raise RuntimeError("DevelopmentAuthProvider refused: DEV_AUTH_ENABLED is false")
        self._session = session
        self._app_env = app_env

    def authenticate(
        self,
        *,
        authorization_header: str | None,
        organization_id_header: str | None,
        default_email: str | None,
    ) -> AuthenticatedPrincipal:
        if self._app_env == "production":
            raise AuthError(
                "Development auth is disabled in production",
                status_code=500,
            )

        email = self._resolve_email(authorization_header, default_email)
        if organization_id_header is None or not organization_id_header.strip():
            raise AuthError("X-Organization-Id header is required")

        try:
            organization_id = uuid.UUID(organization_id_header.strip())
        except ValueError as exc:
            raise AuthError("X-Organization-Id must be a valid UUID") from exc

        user = self._session.scalar(select(User).where(User.email == email))
        if user is None:
            raise AuthError(f"Unknown development user: {email}")

        membership = self._session.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == organization_id,
            )
        )
        if membership is None:
            # Do not reveal whether the organization exists.
            raise AuthError("Not a member of the requested organization", status_code=403)

        return AuthenticatedPrincipal(
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            organization_id=organization_id,
            role=OrganizationRole(membership.role),
            auth_provider=self.provider_name,
        )

    @staticmethod
    def _resolve_email(authorization_header: str | None, default_email: str | None) -> str:
        if authorization_header:
            header = authorization_header.strip()
            if header.startswith(DEV_BEARER_PREFIX):
                email = header[len(DEV_BEARER_PREFIX) :].strip()
                if email:
                    return email.lower()
            raise AuthError(
                "Development auth expects Authorization: Bearer dev:<email>",
            )
        if default_email and default_email.strip():
            return default_email.strip().lower()
        raise AuthError("No development identity provided")
