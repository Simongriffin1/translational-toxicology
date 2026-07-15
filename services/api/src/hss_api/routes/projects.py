"""Project list/create/get/update/archive routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import AuthorizationError, Permission, require_permission
from hss_api.repositories.audit import AuditRepository
from hss_api.repositories.projects import ProjectRepository
from hss_api.schemas.project import (
    ProjectCreate,
    ProjectListResponse,
    ProjectRead,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _forbidden(exc: AuthorizationError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")


@router.get("", response_model=ProjectListResponse)
def list_projects(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectListResponse:
    try:
        require_permission(principal, Permission.PROJECT_READ)
    except AuthorizationError as exc:
        raise _forbidden(exc) from exc

    repo = ProjectRepository(session)
    projects = repo.list_for_organization(principal.organization_id)
    return ProjectListResponse(items=[ProjectRead.model_validate(p) for p in projects])


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectRead:
    try:
        require_permission(principal, Permission.PROJECT_CREATE)
    except AuthorizationError as exc:
        raise _forbidden(exc) from exc

    project = ProjectRepository(session).create(
        organization_id=principal.organization_id,
        created_by=principal.user_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="project.create",
        target_type="project",
        target_id=str(project.id),
        request_id=get_request_id(request),
        metadata={"name": project.name},
    )
    return ProjectRead.model_validate(project)


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectRead:
    try:
        require_permission(principal, Permission.PROJECT_READ)
    except AuthorizationError as exc:
        raise _forbidden(exc) from exc

    project = ProjectRepository(session).get_in_organization(project_id, principal.organization_id)
    if project is None:
        raise _not_found()
    return ProjectRead.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectRead:
    try:
        require_permission(principal, Permission.PROJECT_UPDATE)
    except AuthorizationError as exc:
        raise _forbidden(exc) from exc

    repo = ProjectRepository(session)
    project = repo.get_in_organization(project_id, principal.organization_id)
    if project is None:
        raise _not_found()

    updated = repo.update(project, payload)
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="project.update",
        target_type="project",
        target_id=str(updated.id),
        request_id=get_request_id(request),
        metadata={"version": updated.version},
    )
    return ProjectRead.model_validate(updated)


@router.post("/{project_id}/archive", response_model=ProjectRead)
def archive_project(
    project_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectRead:
    try:
        require_permission(principal, Permission.PROJECT_ARCHIVE)
    except AuthorizationError as exc:
        raise _forbidden(exc) from exc

    repo = ProjectRepository(session)
    project = repo.get_in_organization(project_id, principal.organization_id)
    if project is None:
        raise _not_found()

    archived = repo.archive(project)
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="project.archive",
        target_type="project",
        target_id=str(archived.id),
        request_id=get_request_id(request),
        metadata={"status": archived.status},
    )
    return ProjectRead.model_validate(archived)
