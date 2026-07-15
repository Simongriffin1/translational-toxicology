"""Thin /projects/{id}/copilot/* routes for specialized scientific agents."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from hss_scientific.llm.errors import (
    AgentValidationError,
    LLMDisabledError,
    LLMError,
    PrivacyGuardError,
)

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.config import get_settings
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.routes.project_access import require_project
from hss_api.schemas.copilot import (
    CopilotResponse,
    DecisionReportRequest,
    EvidenceSummarizerRequest,
    ProtocolParserRequest,
    SafetyHypothesisRequest,
    ScientificCriticRequest,
)
from hss_api.services import copilot as copilot_service

router = APIRouter(prefix="/projects/{project_id}/copilot", tags=["copilot"])

CLAIM_BOUNDARY = (
    "Research-use AI assistance only. The LLM does not calculate statistics, "
    "does not determine clinical safety, and must not receive raw expression matrices. "
    "Outputs require experimental validation and critic approval for decision reports."
)


def _audit(
    session: Session,
    *,
    principal: AuthenticatedPrincipal,
    organization_id: uuid.UUID,
    action: str,
    target_id: uuid.UUID,
    request: Request,
    metadata: dict[str, object],
) -> None:
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=organization_id,
        action=action,
        target_type="copilot",
        target_id=str(target_id),
        request_id=get_request_id(request),
        metadata=metadata,
    )


def _map_llm_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LLMDisabledError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message)
    if isinstance(exc, PrivacyGuardError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.message)
    if isinstance(exc, AgentValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.message)
    if isinstance(exc, LLMError):
        code = (
            status.HTTP_504_GATEWAY_TIMEOUT
            if "timeout" in exc.message.lower()
            else status.HTTP_502_BAD_GATEWAY
        )
        return HTTPException(status_code=code, detail=exc.message)
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


def _response(
    *,
    project_id: uuid.UUID,
    agent: str,
    payload: dict[str, object],
) -> CopilotResponse:
    settings = get_settings()
    return CopilotResponse(
        project_id=str(project_id),
        agent=agent,
        payload=payload,
        claim_boundary=CLAIM_BOUNDARY,
        llm_mode=settings.llm_mode_label(),
    )


@router.post(
    "/protocol-parser",
    response_model=CopilotResponse,
    status_code=status.HTTP_200_OK,
)
def protocol_parser(
    project_id: uuid.UUID,
    body: ProtocolParserRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CopilotResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.COPILOT_RUN
    )
    try:
        payload = copilot_service.run_protocol_parser(
            body.description,
            artifact_ids=body.artifact_ids,
            request_id=get_request_id(request) or str(uuid.uuid4()),
        )
    except Exception as exc:  # noqa: BLE001 — mapped below
        if isinstance(exc, (LLMError, PrivacyGuardError, AgentValidationError)):
            raise _map_llm_error(exc) from exc
        raise
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="copilot.protocol_parser.run",
        target_id=project.id,
        request=request,
        metadata={
            "agent": "protocol_parser",
            "artifact_ids": body.artifact_ids,
            "description_chars": len(body.description),
        },
    )
    session.commit()
    return _response(project_id=project.id, agent="protocol_parser", payload=payload)


@router.post(
    "/evidence-summarizer",
    response_model=CopilotResponse,
    status_code=status.HTTP_200_OK,
)
def evidence_summarizer(
    project_id: uuid.UUID,
    body: EvidenceSummarizerRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CopilotResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.COPILOT_RUN
    )
    try:
        payload = copilot_service.run_evidence_summarizer(
            body.evidence_records,
            artifact_ids=body.artifact_ids,
            request_id=get_request_id(request) or str(uuid.uuid4()),
        )
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, (LLMError, PrivacyGuardError, AgentValidationError)):
            raise _map_llm_error(exc) from exc
        raise
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="copilot.evidence_summarizer.run",
        target_id=project.id,
        request=request,
        metadata={
            "agent": "evidence_summarizer",
            "n_evidence": len(body.evidence_records),
            "artifact_ids": body.artifact_ids,
        },
    )
    session.commit()
    return _response(project_id=project.id, agent="evidence_summarizer", payload=payload)


@router.post(
    "/safety-hypothesis",
    response_model=CopilotResponse,
    status_code=status.HTTP_200_OK,
)
def safety_hypothesis(
    project_id: uuid.UUID,
    body: SafetyHypothesisRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CopilotResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.COPILOT_RUN
    )
    try:
        payload = copilot_service.run_safety_hypothesis(
            body.aggregates,
            allowed_evidence_ids=body.allowed_evidence_ids,
            artifact_ids=body.artifact_ids,
            request_id=get_request_id(request) or str(uuid.uuid4()),
        )
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, (LLMError, PrivacyGuardError, AgentValidationError)):
            raise _map_llm_error(exc) from exc
        raise
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="copilot.safety_hypothesis.run",
        target_id=project.id,
        request=request,
        metadata={
            "agent": "safety_hypothesis_generator",
            "n_evidence_ids": len(body.allowed_evidence_ids),
            "artifact_ids": body.artifact_ids,
        },
    )
    session.commit()
    return _response(
        project_id=project.id, agent="safety_hypothesis_generator", payload=payload
    )


@router.post(
    "/scientific-critic",
    response_model=CopilotResponse,
    status_code=status.HTTP_200_OK,
)
def scientific_critic(
    project_id: uuid.UUID,
    body: ScientificCriticRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CopilotResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.COPILOT_RUN
    )
    try:
        payload = copilot_service.run_scientific_critic(
            body.claims,
            allowed_evidence_ids=body.allowed_evidence_ids,
            context=body.context,
            request_id=get_request_id(request) or str(uuid.uuid4()),
        )
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, (LLMError, PrivacyGuardError, AgentValidationError)):
            raise _map_llm_error(exc) from exc
        raise
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="copilot.scientific_critic.run",
        target_id=project.id,
        request=request,
        metadata={
            "agent": "scientific_critic",
            "n_claims": len(body.claims),
        },
    )
    session.commit()
    return _response(project_id=project.id, agent="scientific_critic", payload=payload)


@router.post(
    "/decision-report",
    response_model=CopilotResponse,
    status_code=status.HTTP_200_OK,
)
def decision_report(
    project_id: uuid.UUID,
    body: DecisionReportRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> CopilotResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.COPILOT_RUN
    )
    try:
        payload = copilot_service.run_decision_report(
            critic=body.critic,
            claims_by_id=body.claims_by_id,
            artifact_ids=body.artifact_ids,
            request_id=get_request_id(request) or str(uuid.uuid4()),
        )
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, (LLMError, PrivacyGuardError, AgentValidationError)):
            raise _map_llm_error(exc) from exc
        raise
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="copilot.decision_report.run",
        target_id=project.id,
        request=request,
        metadata={
            "agent": "decision_report_writer",
            "artifact_ids": body.artifact_ids,
        },
    )
    session.commit()
    return _response(
        project_id=project.id, agent="decision_report_writer", payload=payload
    )
