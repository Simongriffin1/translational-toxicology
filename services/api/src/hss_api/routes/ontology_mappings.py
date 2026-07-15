"""Unresolved ontology mappings nested under projects (org-scoped via project)."""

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
from hss_api.repositories.ontology import OntologyRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.routes.serializers import serialize_ontology_mapping
from hss_api.schemas.ontology import (
    OntologyMappingRead,
    OntologyMappingResolve,
    UnresolvedOntologyItem,
    UnresolvedOntologyListResponse,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["ontology-mappings"])


@router.get(
    "/ontology-mappings/unresolved",
    response_model=UnresolvedOntologyListResponse,
)
def list_unresolved_ontology_mappings(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> UnresolvedOntologyListResponse:
    require_project(session, principal, project_id, permission=Permission.ONTOLOGY_READ)
    rows = OntologyRepository(session).list_unresolved(principal.organization_id)
    items = [
        UnresolvedOntologyItem(
            **serialize_ontology_mapping(entity).model_dump(),
            entity_type=kind,
        )
        for kind, entity in rows
    ]
    return UnresolvedOntologyListResponse(items=items)


@router.post(
    "/ontology-mappings/{entity_type}/{entity_id}/resolve",
    response_model=OntologyMappingRead,
)
def resolve_ontology_mapping(
    project_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
    payload: OntologyMappingResolve,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> OntologyMappingRead:
    require_project(session, principal, project_id, permission=Permission.ONTOLOGY_REVIEW)
    repo = OntologyRepository(session)
    entity = repo.get_typed(entity_type, entity_id, principal.organization_id)
    if entity is None:
        raise not_found("Ontology mapping not found")
    try:
        updated = repo.resolve(entity, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="ontology_mapping.resolve",
        target_type=entity_type,
        target_id=str(entity_id),
        request_id=get_request_id(request),
        metadata={
            "mapping_status": updated.mapping_status,
            "approve": payload.approve,
        },
    )
    return serialize_ontology_mapping(updated)
