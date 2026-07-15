"""Static / legacy service-token authentication (AuthPort adapter).

Renamed from interactive static_token production auth.
Must never be enabled in production (Settings refuse).
Intended only for narrow non-production migration / automation, not browsers.
"""

from __future__ import annotations

import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.port import AuthError, AuthenticatedPrincipal
from hss_api.models import OrganizationMembership, User
from hss_api.models.enums import OrganizationRole

LEGACY_STATIC_PROVIDER_NAME = "legacy_static_service_token"
STATIC_TOKEN_PROVIDER_NAME = LEGACY_STATIC_PROVIDER_NAME
BEARER_PREFIX = "Bearer "


class LegacyStaticServiceTokenProvider:
    """Non-production service token→email mapping from env."""

    provider_name = LEGACY_STATIC_PROVIDER_NAME

    def __init__(self, *, token_email_map: dict[str, str], session: Session) -> None:
        if not token_email_map:
            raise RuntimeError("LegacyStaticServiceTokenProvider requires a non-empty token map")
        self._map = {k.strip(): v.strip().lower() for k, v in token_email_map.items() if k and v}
        if not self._map:
            raise RuntimeError("LegacyStaticServiceTokenProvider token map is empty after sanitize")
        self._session = session

    @classmethod
    def from_json(cls, raw: str, session: Session) -> LegacyStaticServiceTokenProvider:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("LEGACY_STATIC_SERVICE_TOKENS must be valid JSON object") from exc
        if not isinstance(data, dict):
            raise RuntimeError("LEGACY_STATIC_SERVICE_TOKENS must be a JSON object of token→email")
        cleaned = {str(k): str(v) for k, v in data.items()}
        return cls(token_email_map=cleaned, session=session)

    def authenticate(
        self,
        *,
        authorization_header: str | None,
        organization_id_header: str | None,
        default_email: str | None,
    ) -> AuthenticatedPrincipal:
        del default_email
        if not authorization_header or not authorization_header.startswith(BEARER_PREFIX):
            raise AuthError("Authorization: Bearer <token> required")
        token = authorization_header[len(BEARER_PREFIX) :].strip()
        if not token or token.startswith("dev:"):
            raise AuthError("Invalid service token")
        email = self._map.get(token)
        if email is None:
            raise AuthError("Invalid credentials", status_code=401)

        if organization_id_header is None or not organization_id_header.strip():
            raise AuthError("X-Organization-Id header is required")
        try:
            organization_id = uuid.UUID(organization_id_header.strip())
        except ValueError as exc:
            raise AuthError("X-Organization-Id must be a valid UUID") from exc

        user = self._session.scalar(select(User).where(User.email == email))
        if user is None:
            raise AuthError("Unknown user for token mapping")
        status = getattr(user, "status", "active")
        if status != "active":
            raise AuthError("User is not active", status_code=403)
        membership = self._session.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == organization_id,
            )
        )
        if membership is None:
            raise AuthError("Not a member of the requested organization", status_code=403)

        return AuthenticatedPrincipal(
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            organization_id=organization_id,
            role=OrganizationRole(membership.role),
            auth_provider=self.provider_name,
        )


StaticTokenAuthProvider = LegacyStaticServiceTokenProvider
