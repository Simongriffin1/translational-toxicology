"""Server-side session lifecycle."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from hss_api.auth.crypto_utils import generate_opaque_token, hash_ip, hash_user_agent, sha256_hex
from hss_api.models.auth_session import UserSession
from hss_api.models.enums import UserStatus
from hss_api.models.user import User


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class SessionError(Exception):
    def __init__(self, message: str, *, status_code: int = 401) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class SessionService:
    def __init__(
        self,
        session: Session,
        *,
        max_age_seconds: int,
        idle_timeout_seconds: int,
    ) -> None:
        self._db = session
        self._max_age = max_age_seconds
        self._idle = idle_timeout_seconds

    def create_session(
        self,
        *,
        user: User,
        provider_issuer: str | None,
        provider_subject: str | None,
        provider_session_id: str | None,
        active_organization_id: uuid.UUID | None,
        user_agent: str | None,
        client_ip: str | None,
    ) -> tuple[UserSession, str, str]:
        """Returns (row, raw_session_token, raw_csrf_token)."""
        now = datetime.now(UTC)
        raw_token = generate_opaque_token(32)
        raw_csrf = generate_opaque_token(32)
        row = UserSession(
            id=uuid.uuid4(),
            user_id=user.id,
            session_token_hash=sha256_hex(raw_token),
            provider_issuer=provider_issuer,
            provider_subject=provider_subject,
            provider_session_id=provider_session_id,
            authenticated_at=now,
            last_activity_at=now,
            expires_at=now + timedelta(seconds=self._max_age),
            user_agent_hash=hash_user_agent(user_agent),
            ip_hash=hash_ip(client_ip),
            active_organization_id=active_organization_id,
            csrf_token_hash=sha256_hex(raw_csrf),
        )
        self._db.add(row)
        user.last_authenticated_at = now
        if user.first_seen_at is None:
            user.first_seen_at = now
        self._db.flush()
        return row, raw_token, raw_csrf

    def resolve(self, raw_token: str | None) -> tuple[UserSession, User]:
        if not raw_token:
            raise SessionError("Not authenticated")
        token_hash = sha256_hex(raw_token)
        row = self._db.scalar(
            select(UserSession).where(UserSession.session_token_hash == token_hash)
        )
        if row is None:
            raise SessionError("Not authenticated")
        now = datetime.now(UTC)
        if row.revoked_at is not None:
            raise SessionError("Session revoked")
        idle_deadline = _aware(row.last_activity_at) + timedelta(seconds=self._idle)
        if idle_deadline <= now:
            row.revoked_at = now
            self._db.flush()
            raise SessionError("Session expired")
        if _aware(row.expires_at) <= now:
            raise SessionError("Session expired")
        user = self._db.get(User, row.user_id)
        if user is None:
            raise SessionError("Not authenticated")
        if user.status != UserStatus.ACTIVE.value:
            raise SessionError("User is not active", status_code=403)
        row.last_activity_at = now
        self._db.flush()
        return row, user

    def revoke(self, raw_token: str | None) -> None:
        if not raw_token:
            return
        token_hash = sha256_hex(raw_token)
        now = datetime.now(UTC)
        self._db.execute(
            update(UserSession)
            .where(UserSession.session_token_hash == token_hash, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self._db.flush()

    def revoke_all_for_user(self, user_id: uuid.UUID) -> int:
        now = datetime.now(UTC)
        result = self._db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self._db.flush()
        return int(getattr(result, "rowcount", 0) or 0)

    def set_active_organization(
        self, row: UserSession, organization_id: uuid.UUID | None
    ) -> None:
        row.active_organization_id = organization_id
        self._db.flush()
