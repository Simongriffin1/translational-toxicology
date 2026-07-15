"""Experiment definition routes nested under projects."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.repositories.experiments import ExperimentRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.routes.serializers import serialize_experiment, serialize_validation_issues
from hss_api.schemas.experiment import (
    ExperimentDefinitionCreate,
    ExperimentDefinitionCreateResponse,
    ExperimentDefinitionListResponse,
    ExperimentDefinitionRead,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["experiment-definitions"])


@router.get("/experiment-definitions", response_model=ExperimentDefinitionListResponse)
def list_experiment_definitions(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ExperimentDefinitionListResponse:
    require_project(session, principal, project_id, permission=Permission.EXPERIMENT_READ)
    items = ExperimentRepository(session).list_for_project(project_id)
    return ExperimentDefinitionListResponse(
        items=[serialize_experiment(e) for e in items],
    )


@router.post(
    "/experiment-definitions",
    response_model=ExperimentDefinitionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment_definition(
    project_id: uuid.UUID,
    payload: ExperimentDefinitionCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ExperimentDefinitionCreateResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.EXPERIMENT_WRITE
    )
    repo = ExperimentRepository(session)
    try:
        experiment, validation = repo.create(
            project_id=project.id,
            organization_id=principal.organization_id,
            created_by=principal.user_id,
            data=payload,
        )
    except LookupError as exc:
        raise not_found(str(exc)) from exc

    issues = serialize_validation_issues(validation.issues)
    if experiment is None:
        AuditRepository(session).record(
            actor_user_id=principal.user_id,
            organization_id=principal.organization_id,
            action="experiment_definition.reject",
            target_type="experiment_definition",
            target_id=str(project_id),
            request_id=get_request_id(request),
            metadata={"codes": [i.code for i in validation.issues]},
        )
        # Commit audit before raising: FastAPI dependency rollback would otherwise drop it.
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "rejected": True,
                "validation_issues": [i.model_dump(mode="json") for i in issues],
            },
        )

    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="experiment_definition.create",
        target_type="experiment_definition",
        target_id=str(experiment.id),
        request_id=get_request_id(request),
        metadata={
            "project_id": str(project.id),
            "flagged": validation.flagged,
            "codes": [i.code for i in validation.issues],
        },
    )
    read = serialize_experiment(experiment, validation_issues=validation.issues)
    return ExperimentDefinitionCreateResponse(
        experiment=read,
        rejected=False,
        validation_issues=issues,
    )


@router.get(
    "/experiment-definitions/{experiment_id}",
    response_model=ExperimentDefinitionRead,
)
def get_experiment_definition(
    project_id: uuid.UUID,
    experiment_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ExperimentDefinitionRead:
    require_project(session, principal, project_id, permission=Permission.EXPERIMENT_READ)
    experiment = ExperimentRepository(session).get_in_project(experiment_id, project_id)
    if experiment is None:
        raise not_found("Experiment definition not found")
    return serialize_experiment(experiment)
