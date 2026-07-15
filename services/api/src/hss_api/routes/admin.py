"""Admin routes: model registry and audit event listing (Phase 11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.models import AuditEvent, ModelProvider, ModelVersion
from hss_api.policies.authorization import AuthorizationError, Permission, require_permission
from hss_api.routes.project_access import forbidden
from hss_api.schemas.analysis_run import (
    AdminModelItem,
    AdminModelListResponse,
    AuditEventListResponse,
    AuditEventRead,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/models", response_model=AdminModelListResponse)
def list_models(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AdminModelListResponse:
    try:
        require_permission(principal, Permission.ADMIN_MODELS_READ)
    except AuthorizationError as exc:
        raise forbidden(exc) from exc

    stmt = (
        select(ModelProvider, ModelVersion)
        .join(ModelVersion, ModelVersion.provider_id == ModelProvider.id)
        .order_by(ModelProvider.name, ModelVersion.model_id)
    )
    items: list[AdminModelItem] = []
    for provider, version in session.execute(stmt).all():
        items.append(
            AdminModelItem(
                provider_name=provider.name,
                provider_mode=provider.mode,
                model_id=version.model_id,
                family=version.family,
                modality=version.modality,
                is_enabled=version.is_enabled,
            )
        )
    return AdminModelListResponse(items=items)


@router.get("/audit", response_model=AuditEventListResponse)
def list_audit_events(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    target_type: str | None = Query(default=None),
    target_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> AuditEventListResponse:
    try:
        require_permission(principal, Permission.ADMIN_AUDIT_READ)
    except AuthorizationError as exc:
        raise forbidden(exc) from exc

    stmt = (
        select(AuditEvent)
        .where(AuditEvent.organization_id == principal.organization_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    )
    if target_type:
        stmt = stmt.where(AuditEvent.target_type == target_type)
    if target_id:
        stmt = stmt.where(AuditEvent.target_id == target_id)
    events = list(session.scalars(stmt).all())
    return AuditEventListResponse(
        items=[
            AuditEventRead(
                id=e.id,
                actor_user_id=e.actor_user_id,
                organization_id=e.organization_id,
                action=e.action,
                target_type=e.target_type,
                target_id=e.target_id,
                request_id=e.request_id,
                metadata=dict(e.metadata_json or {}),
                created_at=e.created_at,
            )
            for e in events
        ]
    )
