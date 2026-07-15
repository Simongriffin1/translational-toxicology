"""Shared project access helpers for nested routes."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.models import Project
from hss_api.policies.authorization import AuthorizationError, Permission, require_permission
from hss_api.repositories.projects import ProjectRepository


def forbidden(exc: AuthorizationError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message)


def not_found(detail: str = "Project not found") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def require_project(
    session: Session,
    principal: AuthenticatedPrincipal,
    project_id: uuid.UUID,
    *,
    permission: Permission,
) -> Project:
    try:
        require_permission(principal, permission)
    except AuthorizationError as exc:
        raise forbidden(exc) from exc

    project = ProjectRepository(session).get_in_organization(project_id, principal.organization_id)
    if project is None:
        raise not_found()
    return project
