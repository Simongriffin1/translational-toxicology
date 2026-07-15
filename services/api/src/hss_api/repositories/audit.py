"""Audit event persistence."""

from __future__ import annotations

import uuid
from collections.abc import Mapping

from sqlalchemy.orm import Session

from hss_api.models import AuditEvent

JsonObject = dict[str, object]

# Keys that must never appear in audit metadata.
FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "api_key",
        "authorization",
        "database_url",
        "raw_dataset",
    }
)


def sanitize_metadata(metadata: Mapping[str, object] | None) -> JsonObject:
    if not metadata:
        return {}
    cleaned: JsonObject = {}
    for key, value in metadata.items():
        lowered = key.lower()
        if lowered in FORBIDDEN_METADATA_KEYS or any(
            part in lowered for part in ("password", "secret", "token", "api_key")
        ):
            continue
        cleaned[key] = value
    return cleaned


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        organization_id: uuid.UUID | None,
        action: str,
        target_type: str,
        target_id: str,
        request_id: str | None,
        metadata: Mapping[str, object] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            request_id=request_id,
            metadata_json=sanitize_metadata(metadata),
        )
        self._session.add(event)
        self._session.flush()
        return event
