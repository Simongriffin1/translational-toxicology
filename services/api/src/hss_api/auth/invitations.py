"""Organization invitation lifecycle."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from hss_api.auth.crypto_utils import generate_opaque_token, sha256_hex
from hss_api.models.auth_session import OrganizationInvitation
from hss_api.models.enums import OrganizationRole
from hss_api.models.user import OrganizationMembership, User


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class InvitationError(Exception):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class InvitationService:
    def __init__(self, db: Session, *, default_ttl_hours: int = 72) -> None:
        self._db = db
        self._ttl = default_ttl_hours

    def create(
        self,
        *,
        organization_id: uuid.UUID,
        email: str,
        role: OrganizationRole,
        inviter_user_id: uuid.UUID,
    ) -> tuple[OrganizationInvitation, str]:
        if role not in OrganizationRole:
            raise InvitationError("Invalid role")
        now = datetime.now(UTC)
        raw = generate_opaque_token(32)
        row = OrganizationInvitation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            email=email.strip().lower(),
            role=role.value,
            inviter_user_id=inviter_user_id,
            token_hash=sha256_hex(raw),
            expires_at=now + timedelta(hours=self._ttl),
            metadata_json={},
        )
        self._db.add(row)
        self._db.flush()
        return row, raw

    def revoke(
        self, invitation_id: uuid.UUID, *, organization_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> OrganizationInvitation:
        row = self._db.get(OrganizationInvitation, invitation_id)
        if row is None or row.organization_id != organization_id:
            raise InvitationError("Invitation not found", status_code=404)
        if row.accepted_at is not None or row.revoked_at is not None:
            raise InvitationError("Invitation is no longer pending")
        row.revoked_at = datetime.now(UTC)
        row.revoked_by_user_id = actor_user_id
        self._db.flush()
        return row

    def accept(
        self,
        *,
        raw_token: str,
        user: User,
        require_verified_email: bool = True,
    ) -> OrganizationMembership:
        token_hash = sha256_hex(raw_token)
        row = self._db.scalar(
            select(OrganizationInvitation).where(OrganizationInvitation.token_hash == token_hash)
        )
        # Uniform message — avoid enumeration of token validity details.
        invalid = InvitationError("Invitation is invalid or expired", status_code=400)
        if row is None:
            raise invalid
        now = datetime.now(UTC)
        if row.revoked_at is not None or row.accepted_at is not None or _aware(row.expires_at) <= now:
            raise invalid
        if require_verified_email and user.email_verified_at is None:
            raise InvitationError("Verified email required to accept invitation", status_code=403)
        if user.email.strip().lower() != row.email.strip().lower():
            raise InvitationError("Invitation email does not match authenticated user", status_code=403)

        existing = self._db.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == row.organization_id,
                OrganizationMembership.user_id == user.id,
            )
        )
        if existing is not None:
            row.accepted_at = now
            row.accepted_by_user_id = user.id
            self._db.flush()
            return existing

        membership = OrganizationMembership(
            id=uuid.uuid4(),
            organization_id=row.organization_id,
            user_id=user.id,
            role=row.role,
        )
        self._db.add(membership)
        row.accepted_at = now
        row.accepted_by_user_id = user.id
        if user.status == "pending_invitation":
            user.status = "active"
        self._db.flush()
        return membership


def count_active_admins(db: Session, organization_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.role == OrganizationRole.ORGANIZATION_ADMIN.value,
            )
        )
        or 0
    )


def ensure_not_last_admin(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    new_role: OrganizationRole | None,
) -> None:
    """Prevent removing or demoting the last organization_admin."""
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if membership is None:
        return
    if membership.role != OrganizationRole.ORGANIZATION_ADMIN.value:
        return
    demoting = new_role is None or new_role != OrganizationRole.ORGANIZATION_ADMIN
    if demoting and count_active_admins(db, organization_id) <= 1:
        raise InvitationError(
            "Cannot remove or demote the last organization_admin without transfer",
            status_code=400,
        )
