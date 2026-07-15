"""Candidate CRUD and target/off-target assignment (nested under projects)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.repositories.candidates import CandidateRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.routes.serializers import (
    serialize_candidate,
    serialize_candidate_off_target,
    serialize_candidate_target,
)
from hss_api.schemas.candidate import (
    CandidateCreate,
    CandidateListResponse,
    CandidateRead,
    CandidateUpdate,
    OffTargetAssignmentCreate,
    OffTargetAssignmentResponse,
    TargetAssignmentCreate,
    TargetAssignmentResponse,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["candidates"])


@router.get("/candidates", response_model=CandidateListResponse)
def list_candidates(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CandidateListResponse:
    require_project(session, principal, project_id, permission=Permission.CANDIDATE_READ)
    items = CandidateRepository(session).list_for_project(project_id)
    return CandidateListResponse(items=[serialize_candidate(c) for c in items])


@router.post("/candidates", response_model=CandidateRead, status_code=status.HTTP_201_CREATED)
def create_candidate(
    project_id: uuid.UUID,
    payload: CandidateCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CandidateRead:
    project = require_project(session, principal, project_id, permission=Permission.CANDIDATE_WRITE)
    candidate = CandidateRepository(session).create(
        project_id=project.id,
        organization_id=principal.organization_id,
        created_by=principal.user_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="candidate.create",
        target_type="candidate",
        target_id=str(candidate.id),
        request_id=get_request_id(request),
        metadata={"project_id": str(project.id), "name": candidate.name},
    )
    return serialize_candidate(candidate)


@router.get("/candidates/{candidate_id}", response_model=CandidateRead)
def get_candidate(
    project_id: uuid.UUID,
    candidate_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CandidateRead:
    require_project(session, principal, project_id, permission=Permission.CANDIDATE_READ)
    candidate = CandidateRepository(session).get_in_project(candidate_id, project_id)
    if candidate is None:
        raise not_found("Candidate not found")
    return serialize_candidate(candidate)


@router.patch("/candidates/{candidate_id}", response_model=CandidateRead)
def update_candidate(
    project_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: CandidateUpdate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CandidateRead:
    require_project(session, principal, project_id, permission=Permission.CANDIDATE_WRITE)
    repo = CandidateRepository(session)
    candidate = repo.get_in_project(candidate_id, project_id)
    if candidate is None:
        raise not_found("Candidate not found")
    updated = repo.update(
        candidate,
        organization_id=principal.organization_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="candidate.update",
        target_type="candidate",
        target_id=str(updated.id),
        request_id=get_request_id(request),
        metadata={"project_id": str(project_id)},
    )
    return serialize_candidate(updated)


@router.post(
    "/candidates/{candidate_id}/targets",
    response_model=TargetAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_target(
    project_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: TargetAssignmentCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> TargetAssignmentResponse:
    require_project(session, principal, project_id, permission=Permission.CANDIDATE_WRITE)
    repo = CandidateRepository(session)
    candidate = repo.get_in_project(candidate_id, project_id)
    if candidate is None:
        raise not_found("Candidate not found")
    link, unrecognized = repo.assign_target(
        candidate,
        organization_id=principal.organization_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="candidate.assign_target",
        target_type="candidate_target",
        target_id=str(link.id),
        request_id=get_request_id(request),
        metadata={
            "candidate_id": str(candidate_id),
            "identifier": payload.identifier,
            "unrecognized": unrecognized,
        },
    )
    return TargetAssignmentResponse(
        assignment=serialize_candidate_target(link),
        unrecognized_identifier=unrecognized,
    )


@router.post(
    "/candidates/{candidate_id}/off-targets",
    response_model=OffTargetAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_off_target(
    project_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: OffTargetAssignmentCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> OffTargetAssignmentResponse:
    require_project(session, principal, project_id, permission=Permission.CANDIDATE_WRITE)
    repo = CandidateRepository(session)
    candidate = repo.get_in_project(candidate_id, project_id)
    if candidate is None:
        raise not_found("Candidate not found")
    link, unrecognized = repo.assign_off_target(
        candidate,
        organization_id=principal.organization_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="candidate.assign_off_target",
        target_type="candidate_off_target",
        target_id=str(link.id),
        request_id=get_request_id(request),
        metadata={
            "candidate_id": str(candidate_id),
            "identifier": payload.identifier,
            "unrecognized": unrecognized,
        },
    )
    return OffTargetAssignmentResponse(
        assignment=serialize_candidate_off_target(link),
        unrecognized_identifier=unrecognized,
    )
