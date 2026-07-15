"""Deletion and retention policy hooks for immutable file artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RetentionDecision:
    """Whether an artifact may be soft-deleted or must be retained."""

    may_delete: bool
    reason: str
    retain_until: datetime | None = None


class RetentionPolicyPort(Protocol):
    def evaluate(
        self,
        *,
        created_at: datetime,
        immutable: bool,
        soft_deleted: bool,
    ) -> RetentionDecision:
        """Return retention decision without mutating storage."""


class DefaultRetentionPolicy:
    """MVP: immutable artifacts are retained; soft-delete allowed after grace period."""

    def __init__(self, *, soft_delete_grace_days: int = 30) -> None:
        self._grace = timedelta(days=soft_delete_grace_days)

    def evaluate(
        self,
        *,
        created_at: datetime,
        immutable: bool,
        soft_deleted: bool,
    ) -> RetentionDecision:
        if immutable and not soft_deleted:
            return RetentionDecision(
                may_delete=False,
                reason="immutable_artifact_requires_soft_delete_first",
                retain_until=None,
            )
        if soft_deleted:
            retain_until = created_at + self._grace
            now = datetime.now(UTC)
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=UTC)
            if now < retain_until:
                return RetentionDecision(
                    may_delete=False,
                    reason="within_soft_delete_grace_period",
                    retain_until=retain_until,
                )
            return RetentionDecision(
                may_delete=True,
                reason="grace_period_elapsed",
                retain_until=retain_until,
            )
        return RetentionDecision(may_delete=True, reason="mutable_artifact")
