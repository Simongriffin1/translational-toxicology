"""Map OIDC (issuer, subject) to local users; never auto-bind on unverified email alone."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.models.auth_session import ExternalIdentity
from hss_api.models.enums import UserStatus
from hss_api.models.user import User


class IdentityError(Exception):
    def __init__(self, message: str, *, status_code: int = 403) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def minimize_claims(claims: dict[str, Any]) -> dict[str, Any]:
    allowed = ("email_verified", "name", "preferred_username")
    out: dict[str, Any] = {}
    for key in allowed:
        if key in claims:
            out[key] = claims[key]
    return out


def resolve_or_create_user_from_oidc(
    db: Session,
    *,
    issuer: str,
    subject: str,
    email: str | None,
    email_verified: bool,
    display_name: str | None,
    claims: dict[str, Any],
) -> tuple[User, ExternalIdentity, bool]:
    """Return (user, identity, created_identity).

    Does not grant organization membership. Does not bind an existing user by
    email unless an ExternalIdentity already exists for (iss, sub).
    """
    now = datetime.now(UTC)
    identity = db.scalar(
        select(ExternalIdentity).where(
            ExternalIdentity.issuer == issuer,
            ExternalIdentity.subject == subject,
            ExternalIdentity.disconnected_at.is_(None),
        )
    )
    if identity is not None:
        user = db.get(User, identity.user_id)
        if user is None:
            raise IdentityError("Identity mapping broken")
        if user.status in {UserStatus.DISABLED.value, UserStatus.DEPROVISIONED.value}:
            raise IdentityError("User is disabled", status_code=403)
        identity.last_authenticated_at = now
        identity.email = email
        identity.email_verified = email_verified
        if display_name:
            identity.display_name = display_name
            user.display_name = display_name
        identity.claims_minimized = minimize_claims(claims)
        if email_verified and email:
            user.email_verified_at = now
        db.flush()
        return user, identity, False

    # New identity: create a user if needed. Do NOT attach to existing email user
    # without an explicit invitation acceptance / admin link (safety).
    if not email or not email_verified:
        raise IdentityError(
            "Verified email required for first-time OIDC registration",
            status_code=403,
        )
    normalized = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        # Require explicit invitation acceptance path to bind issuer/sub.
        raise IdentityError(
            "Existing account requires invitation acceptance to link OIDC identity",
            status_code=403,
        )

    user = User(
        id=uuid.uuid4(),
        email=normalized,
        display_name=display_name or normalized.split("@")[0],
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        first_seen_at=now,
        last_authenticated_at=now,
    )
    db.add(user)
    db.flush()
    identity = ExternalIdentity(
        id=uuid.uuid4(),
        user_id=user.id,
        issuer=issuer,
        subject=subject,
        email=normalized,
        email_verified=True,
        display_name=display_name,
        claims_minimized=minimize_claims(claims),
        last_authenticated_at=now,
    )
    db.add(identity)
    db.flush()
    return user, identity, True


def link_identity_to_user(
    db: Session,
    *,
    user: User,
    issuer: str,
    subject: str,
    email: str | None,
    email_verified: bool,
    display_name: str | None,
    claims: dict[str, Any],
) -> ExternalIdentity:
    """Explicit link used after invitation acceptance."""
    now = datetime.now(UTC)
    existing = db.scalar(
        select(ExternalIdentity).where(
            ExternalIdentity.issuer == issuer,
            ExternalIdentity.subject == subject,
        )
    )
    if existing is not None and existing.disconnected_at is None:
        if existing.user_id != user.id:
            raise IdentityError("OIDC identity already linked to another user")
        return existing
    identity = ExternalIdentity(
        id=uuid.uuid4(),
        user_id=user.id,
        issuer=issuer,
        subject=subject,
        email=email,
        email_verified=email_verified,
        display_name=display_name,
        claims_minimized=minimize_claims(claims),
        last_authenticated_at=now,
    )
    db.add(identity)
    db.flush()
    return identity
