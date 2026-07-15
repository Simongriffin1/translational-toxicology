"""Authentication port — adapter boundary for future IdP providers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from hss_api.models.enums import OrganizationRole


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Resolved caller identity in an organization context."""

    user_id: uuid.UUID
    email: str
    display_name: str
    organization_id: uuid.UUID
    role: OrganizationRole
    auth_provider: str
    session_id: uuid.UUID | None = None


class AuthPort(Protocol):
    """Provider-independent authentication interface."""

    provider_name: str

    def authenticate(
        self,
        *,
        authorization_header: str | None,
        organization_id_header: str | None,
        default_email: str | None,
    ) -> AuthenticatedPrincipal:
        """Resolve a principal or raise AuthError."""
        ...


class AuthError(Exception):
    """Authentication failure (credentials / provider misconfiguration)."""

    def __init__(self, message: str, *, status_code: int = 401) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
