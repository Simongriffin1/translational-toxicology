"""Organization membership administration and invitations."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.invitations import (
    InvitationError,
    InvitationService,
    ensure_not_last_admin,
)
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.auth.sessions import SessionService
from hss_api.config import Settings, get_settings
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.models.enums import OrganizationRole, UserStatus
from hss_api.models.user import OrganizationMembership, User
from hss_api.policies.authorization import Permission, require_permission
from hss_api.repositories.audit import AuditRepository

router = APIRouter(prefix="/organizations", tags=["organizations"])


class MemberRead(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str
    role: OrganizationRole
    status: str


class InviteCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: OrganizationRole = OrganizationRole.SCIENTIST


class InviteCreated(BaseModel):
    invitation_id: uuid.UUID
    email: str
    role: OrganizationRole
    expires_at: datetime
    # Returned once — never stored in plaintext.
    token: str


class RoleChangeRequest(BaseModel):
    role: OrganizationRole


def _require_membership_admin(principal: AuthenticatedPrincipal) -> None:
    try:
        require_permission(principal, Permission.MEMBERSHIP_ADMIN)
    except Exception as exc:
        raise HTTPException(status_code=403, detail="Forbidden") from exc
    if principal.role != OrganizationRole.ORGANIZATION_ADMIN:
        raise HTTPException(status_code=403, detail="Forbidden")


@router.get("/{organization_id}/members", response_model=list[MemberRead])
def list_members(
    organization_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> list[MemberRead]:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    rows = db.scalars(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id
        )
    ).all()
    out: list[MemberRead] = []
    for m in rows:
        user = db.get(User, m.user_id)
        if user is None:
            continue
        out.append(
            MemberRead(
                user_id=user.id,
                email=user.email,
                display_name=user.display_name,
                role=OrganizationRole(m.role),
                status=getattr(user, "status", "active"),
            )
        )
    return out


@router.post("/{organization_id}/invitations", response_model=InviteCreated)
def create_invitation(
    organization_id: uuid.UUID,
    body: InviteCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> InviteCreated:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        OrganizationRole(body.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid role") from exc
    invite, raw = InvitationService(db).create(
        organization_id=organization_id,
        email=str(body.email),
        role=body.role,
        inviter_user_id=principal.user_id,
    )
    AuditRepository(db).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action="auth.invitation_created",
        target_type="organization_invitation",
        target_id=str(invite.id),
        request_id=get_request_id(request),
        metadata={"role": body.role.value, "email_domain": str(body.email).split("@")[-1]},
    )
    db.commit()
    return InviteCreated(
        invitation_id=invite.id,
        email=invite.email,
        role=OrganizationRole(invite.role),
        expires_at=invite.expires_at,
        token=raw,
    )


@router.post("/{organization_id}/invitations/{invitation_id}/revoke")
def revoke_invitation(
    organization_id: uuid.UUID,
    invitation_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        InvitationService(db).revoke(
            invitation_id, organization_id=organization_id, actor_user_id=principal.user_id
        )
    except InvitationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    AuditRepository(db).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action="auth.invitation_revoked",
        target_type="organization_invitation",
        target_id=str(invitation_id),
        request_id=get_request_id(request),
        metadata={},
    )
    db.commit()
    return {"status": "revoked"}


@router.patch("/{organization_id}/members/{user_id}")
def change_role(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    body: RoleChangeRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> MemberRead:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        ensure_not_last_admin(
            db, organization_id=organization_id, user_id=user_id, new_role=body.role
        )
    except InvitationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    membership.role = body.role.value
    SessionService(
        db,
        max_age_seconds=settings.session_max_age,
        idle_timeout_seconds=settings.session_idle_timeout,
    ).revoke_all_for_user(user_id)
    AuditRepository(db).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action="auth.role_changed",
        target_type="user",
        target_id=str(user_id),
        request_id=get_request_id(request),
        metadata={"role": body.role.value},
    )
    db.commit()
    user = db.get(User, user_id)
    assert user is not None
    return MemberRead(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=body.role,
        status=getattr(user, "status", "active"),
    )


@router.delete("/{organization_id}/members/{user_id}")
def remove_member(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        ensure_not_last_admin(
            db, organization_id=organization_id, user_id=user_id, new_role=None
        )
    except InvitationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(membership)
    SessionService(
        db,
        max_age_seconds=settings.session_max_age,
        idle_timeout_seconds=settings.session_idle_timeout,
    ).revoke_all_for_user(user_id)
    AuditRepository(db).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action="auth.membership_removed",
        target_type="user",
        target_id=str(user_id),
        request_id=get_request_id(request),
        metadata={},
    )
    db.commit()
    return {"status": "removed"}


@router.post("/{organization_id}/members/{user_id}/disable")
def disable_user(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _require_membership_admin(principal)
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Not found")
    user = db.get(User, user_id)
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if user is None or membership is None:
        raise HTTPException(status_code=404, detail="Not found")
    user.status = UserStatus.DISABLED.value
    SessionService(
        db,
        max_age_seconds=settings.session_max_age,
        idle_timeout_seconds=settings.session_idle_timeout,
    ).revoke_all_for_user(user_id)
    AuditRepository(db).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action="auth.user_disabled",
        target_type="user",
        target_id=str(user_id),
        request_id=get_request_id(request),
        metadata={},
    )
    db.commit()
    return {"status": "disabled"}
