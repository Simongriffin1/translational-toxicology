"""Scientist-facing AnalysisRun result workflow routes (Phase 11)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.models.analysis_run import AnalysisRun
from hss_api.policies.authorization import Permission
from hss_api.repositories.analysis_runs import (
    AnalysisRunImmutableError,
    AnalysisRunRepository,
    AnalysisRunValidationError,
)
from hss_api.repositories.audit import AuditRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.schemas.analysis_run import (
    AnalysisConfigPreviewRequest,
    AnalysisConfigValidateRequest,
    AnalysisReproducibilityResponse,
    AnalysisRunCreate,
    AnalysisRunListResponse,
    AnalysisRunRead,
    AnalysisRunRerunRequest,
    AnalysisRunStageRead,
    AnalysisRunStagesResponse,
    AnalysisRunSummary,
    AnalysisSectionResponse,
    ReportHtmlResponse,
)
from hss_api.services.analysis_pipeline import (
    preview_analysis_configuration,
    validate_analysis_configuration,
)
from hss_api.services.analysis_report import (
    CLAIM_BOUNDARY,
    SECTION_KEYS,
    rows_to_csv,
)

router = APIRouter(prefix="/projects/{project_id}/runs", tags=["analysis-runs"])

SECTION_TO_ATTR = {
    "qc": "qc_payload",
    "expression": "expression_payload",
    "pathways": "pathway_payload",
    "safety": "safety_payload",
    "recommendations": "recommendations_payload",
    "critic": "critic_payload",
}

TABLE_SECTION_HINT = {
    "qc": "qc",
    "expression": "expression",
    "pathways": "pathways",
    "safety": "safety",
    "recommendations": "recommendations",
}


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
        target_type="analysis_run",
        target_id=str(target_id),
        request_id=get_request_id(request),
        metadata=metadata,
    )


def _summary(run: AnalysisRun) -> AnalysisRunSummary:
    return AnalysisRunSummary(
        id=run.id,
        project_id=run.project_id,
        organization_id=run.organization_id,
        status=run.status,
        run_mode=run.run_mode,
        version=run.version,
        version_group_id=run.version_group_id,
        parent_run_id=run.parent_run_id,
        immutable=run.immutable,
        candidate_ids=[str(c) for c in (run.candidate_ids or [])],
        experiment_definition_id=run.experiment_definition_id,
        dataset_version_ids=[str(d) for d in (run.dataset_version_ids or [])],
        simulation_run_id=run.simulation_run_id,
        model_name=run.model_name,
        model_version=run.model_version,
        pipeline_version=run.pipeline_version,
        analysis_configuration=dict(run.analysis_configuration or {}),
        evidence_composition=dict(run.evidence_composition or {}),
        uncertainty_status=run.uncertainty_status,
        warnings=list(run.warnings or []),
        error_message=run.error_message,
        has_report=bool(run.report_html),
        audit_path=f"/admin/audit?target_type=analysis_run&target_id={run.id}",
        reproducibility=dict(run.reproducibility or {}),
        input_hashes=list(run.input_hashes or []),
        output_hashes=list(run.output_hashes or []),
        processing_steps=list(run.processing_steps or []),
        seed=run.seed,
        cancel_requested=bool(run.cancel_requested),
        job_id=run.job_id,
        created_at=run.created_at,
        completed_at=run.completed_at,
        claim_boundary=CLAIM_BOUNDARY,
    )


def _read(run: AnalysisRun) -> AnalysisRunRead:
    tables = list((run.table_artifacts or {}).keys())
    available: list[str] = []
    for key, attr in SECTION_TO_ATTR.items():
        if getattr(run, attr) is not None:
            available.append(key)
    base = _summary(run)
    return AnalysisRunRead(
        **base.model_dump(),
        qc_payload=run.qc_payload,
        expression_payload=run.expression_payload,
        pathway_payload=run.pathway_payload,
        safety_payload=run.safety_payload,
        recommendations_payload=run.recommendations_payload,
        critic_payload=run.critic_payload,
        available_tables=tables,
        available_sections=available,
    )


def _get_run(
    session: Session,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
) -> AnalysisRun:
    run = AnalysisRunRepository(session).get_in_project(project_id, run_id)
    if run is None:
        raise not_found("Analysis run not found")
    return run


def _cfg_dict(body_cfg: Any) -> dict[str, Any]:
    if hasattr(body_cfg, "model_dump"):
        dumped = body_cfg.model_dump()
        return dumped if isinstance(dumped, dict) else {}
    if isinstance(body_cfg, dict):
        return dict(body_cfg)
    return {}


@router.get("", response_model=AnalysisRunListResponse)
def list_runs(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunListResponse:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    items = AnalysisRunRepository(session).list_for_project(project_id)
    return AnalysisRunListResponse(items=[_summary(r) for r in items])


@router.post("/preview-config")
def preview_config(
    project_id: uuid.UUID,
    body: AnalysisConfigPreviewRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    return preview_analysis_configuration(
        session,
        organization_id=project.organization_id,
        dataset_version_ids=body.dataset_version_ids,
        configuration=_cfg_dict(body.analysis_configuration),
    )


@router.post("/validate-config")
def validate_config(
    project_id: uuid.UUID,
    body: AnalysisConfigValidateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> dict[str, Any]:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_RUN)
    return validate_analysis_configuration(
        _cfg_dict(body.analysis_configuration),
        require_confirmed=body.require_confirmed,
    )


@router.post("", response_model=AnalysisRunRead, status_code=status.HTTP_201_CREATED)
def create_run(
    project_id: uuid.UUID,
    body: AnalysisRunCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunRead:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    assert body.run_mode is not None
    try:
        run = AnalysisRunRepository(session).create(
            project_id=project.id,
            organization_id=project.organization_id,
            created_by=principal.user_id,
            candidate_ids=body.candidate_ids,
            experiment_definition_id=body.experiment_definition_id,
            dataset_version_ids=body.dataset_version_ids,
            simulation_run_id=body.simulation_run_id,
            model_name=body.model_name,
            model_version=body.model_version,
            pipeline_version=body.pipeline_version,
            run_mode=body.run_mode,
            analysis_configuration=_cfg_dict(body.analysis_configuration),
            use_demo_fixture=body.use_demo_fixture,
            outcome=body.outcome,
            include_generated=body.include_generated,
            seed=body.seed,
        )
    except AnalysisRunValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis_run.create",
        target_id=run.id,
        request=request,
        metadata={
            "status": run.status,
            "version": run.version,
            "outcome": body.outcome,
            "run_mode": run.run_mode,
            "include_generated": body.include_generated,
            "use_demo_fixture": body.use_demo_fixture,
        },
    )
    session.commit()
    return _read(run)


@router.get("/{run_id}", response_model=AnalysisRunRead)
def get_run(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunRead:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    return _read(_get_run(session, project_id, run_id))


@router.get("/{run_id}/summary", response_model=AnalysisRunSummary)
def get_run_summary(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunSummary:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    return _summary(_get_run(session, project_id, run_id))


@router.get("/{run_id}/stages", response_model=AnalysisRunStagesResponse)
def get_stages(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunStagesResponse:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    run = _get_run(session, project_id, run_id)
    items = AnalysisRunRepository(session).list_stages(run.id)
    return AnalysisRunStagesResponse(
        run_id=run.id,
        items=[
            AnalysisRunStageRead(
                id=s.id,
                analysis_run_id=s.analysis_run_id,
                stage_name=s.stage_name,
                status=s.status,
                sequence=s.sequence,
                started_at=s.started_at,
                completed_at=s.completed_at,
                pipeline_version=s.pipeline_version,
                method_version=s.method_version,
                warnings=list(s.warnings or []),
                limitations=list(s.limitations or []),
                failure_category=s.failure_category,
                failure_message=s.failure_message,
                diagnostic_ref=s.diagnostic_ref,
            )
            for s in items
        ],
    )


@router.get("/{run_id}/reproducibility", response_model=AnalysisReproducibilityResponse)
def get_reproducibility(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisReproducibilityResponse:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    run = _get_run(session, project_id, run_id)
    return AnalysisReproducibilityResponse(
        run_id=run.id,
        run_mode=run.run_mode,
        reproducibility=dict(run.reproducibility or {}),
        input_hashes=list(run.input_hashes or []),
        output_hashes=list(run.output_hashes or []),
        processing_steps=list(run.processing_steps or []),
        pipeline_version=run.pipeline_version,
        analysis_configuration=dict(run.analysis_configuration or {}),
    )


@router.post("/{run_id}/start", response_model=AnalysisRunRead)
def start_run(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunRead:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    run = _get_run(session, project_id, run_id)
    try:
        updated = AnalysisRunRepository(session).start_run(run)
    except AnalysisRunValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except AnalysisRunImmutableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis_run.start",
        target_id=updated.id,
        request=request,
        metadata={"status": updated.status, "run_mode": updated.run_mode},
    )
    session.commit()
    return _read(updated)


@router.post("/{run_id}/cancel", response_model=AnalysisRunRead)
def cancel_run(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunRead:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    run = _get_run(session, project_id, run_id)
    try:
        updated = AnalysisRunRepository(session).request_cancel(run)
    except AnalysisRunImmutableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis_run.cancel",
        target_id=updated.id,
        request=request,
        metadata={"status": updated.status, "cancel_requested": updated.cancel_requested},
    )
    session.commit()
    return _read(updated)


@router.get("/{run_id}/sections/{section}", response_model=AnalysisSectionResponse)
def get_section(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    section: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisSectionResponse:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    if section not in SECTION_TO_ATTR:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown section. Expected one of: {', '.join(SECTION_KEYS)}",
        )
    run = _get_run(session, project_id, run_id)
    payload: dict[str, Any] | None = getattr(run, SECTION_TO_ATTR[section])
    return AnalysisSectionResponse(
        run_id=run.id,
        section=section,
        payload=payload,
        empty=payload is None,
        claim_boundary=CLAIM_BOUNDARY,
        download_table=TABLE_SECTION_HINT.get(section),
    )


@router.get("/{run_id}/tables/{table_name}")
def download_table(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    table_name: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> Response:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    run = _get_run(session, project_id, run_id)
    tables = run.table_artifacts or {}
    if table_name not in tables:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Table '{table_name}' not found for this run",
        )
    rows = tables[table_name]
    if not isinstance(rows, list):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Table artifact is not a list of rows",
        )
    csv_text = rows_to_csv(rows)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{run_id}_{table_name}.csv"'
        },
    )


@router.get("/{run_id}/report", response_model=ReportHtmlResponse)
def get_report(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ReportHtmlResponse:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    run = _get_run(session, project_id, run_id)
    if not run.report_html:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not generated for this run",
        )
    return ReportHtmlResponse(
        run_id=run.id,
        html=run.report_html,
        generated_at=run.report_generated_at,
        section_count=15,
        pdf_available=False,
    )


@router.post("/{run_id}/report", response_model=ReportHtmlResponse)
def generate_report(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ReportHtmlResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    run = _get_run(session, project_id, run_id)
    try:
        updated = AnalysisRunRepository(session).regenerate_report(run)
    except AnalysisRunValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis_run.report_generate",
        target_id=updated.id,
        request=request,
        metadata={"has_report": True, "run_mode": updated.run_mode},
    )
    session.commit()
    return ReportHtmlResponse(
        run_id=updated.id,
        html=updated.report_html or "",
        generated_at=updated.report_generated_at,
        section_count=15,
        pdf_available=False,
    )


@router.post("/{run_id}/rerun", response_model=AnalysisRunRead, status_code=status.HTTP_201_CREATED)
def rerun_analysis(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    body: AnalysisRunRerunRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisRunRead:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    parent = _get_run(session, project_id, run_id)
    try:
        new_run = AnalysisRunRepository(session).rerun(
            parent=parent,
            created_by=principal.user_id,
            run_mode=body.run_mode,
            use_demo_fixture=body.use_demo_fixture,
            outcome=body.outcome,
            include_generated=body.include_generated,
            analysis_configuration=(
                _cfg_dict(body.analysis_configuration)
                if body.analysis_configuration is not None
                else None
            ),
        )
    except AnalysisRunValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis_run.rerun",
        target_id=new_run.id,
        request=request,
        metadata={
            "parent_run_id": str(parent.id),
            "version": new_run.version,
            "status": new_run.status,
            "run_mode": new_run.run_mode,
        },
    )
    session.commit()
    return _read(new_run)


@router.get("/{run_id}/report.html")
def get_report_html_document(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> Response:
    require_project(session, principal, project_id, permission=Permission.ANALYSIS_READ)
    run = _get_run(session, project_id, run_id)
    if not run.report_html:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not generated for this run",
        )
    return Response(content=run.report_html, media_type="text/html; charset=utf-8")


def assert_run_in_org_via_select(
    session: Session, organization_id: uuid.UUID, run_id: uuid.UUID
) -> AnalysisRun | None:
    """Helper retained for tests / admin tooling."""
    stmt = select(AnalysisRun).where(
        AnalysisRun.id == run_id,
        AnalysisRun.organization_id == organization_id,
    )
    return session.scalars(stmt).first()
