"""Deletion workflow hooks for org/project/user data (Phase 14).

These are orchestration hooks — not automated GDPR/CCPA compliance claims.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.orm import Session

from hss_api.logging import get_logger
from hss_scientific.ingest.retention import DefaultRetentionPolicy, RetentionDecision

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DeletionRequest:
    organization_id: uuid.UUID
    requested_by: uuid.UUID
    reason: str
    requested_at: datetime


class DeletionWorkflowPort(Protocol):
    def request_project_deletion(
        self, session: Session, *, project_id: uuid.UUID, request: DeletionRequest
    ) -> RetentionDecision:
        ...

    def request_artifact_hard_delete(
        self,
        *,
        created_at: datetime,
        immutable: bool,
        soft_deleted: bool,
    ) -> RetentionDecision:
        ...


class DefaultDeletionWorkflow:
    """Soft-delete first; hard-delete gated by retention policy."""

    def __init__(self, retention: DefaultRetentionPolicy | None = None) -> None:
        self._retention = retention or DefaultRetentionPolicy()

    def request_project_deletion(
        self, session: Session, *, project_id: uuid.UUID, request: DeletionRequest
    ) -> RetentionDecision:
        logger.info(
            "deletion_workflow_project_requested",
            project_id=str(project_id),
            organization_id=str(request.organization_id),
            requested_by=str(request.requested_by),
            reason=request.reason,
            # Never log secrets; reason is operator-supplied free text (may be audited).
        )
        # Actual archive/soft-delete is performed by ProjectRepository.archive callers.
        return RetentionDecision(
            may_delete=False,
            reason="project_soft_delete_required_before_purge",
            retain_until=None,
        )

    def request_artifact_hard_delete(
        self,
        *,
        created_at: datetime,
        immutable: bool,
        soft_deleted: bool,
    ) -> RetentionDecision:
        return self._retention.evaluate(
            created_at=created_at,
            immutable=immutable,
            soft_deleted=soft_deleted,
        )


def now_utc() -> datetime:
    return datetime.now(UTC)
