"""Analysis routes wrapping hss_scientific (bulk RNA, pathway, prioritization, recommendations)."""

from __future__ import annotations

import uuid

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from hss_scientific.api import (
    analyze_bulk_rna,
    analyze_pathways_ora,
    analyze_pathways_ranked,
    prioritize_molecular_safety,
    recommend_next_experiments,
)

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.routes.project_access import require_project
from hss_api.schemas.analysis import (
    AnalysisResponse,
    BulkRnaAnalysisRequest,
    PathwayOraRequest,
    PathwayRankedRequest,
    PrioritizationRequest,
    RecommendationRequest,
)

router = APIRouter(prefix="/projects/{project_id}/analyses", tags=["analyses"])

CLAIM_BOUNDARY = (
    "Research-use molecular hypotheses and prioritization only. "
    "Not a clinical toxicity probability, safety verdict, or proof of toxicity. "
    "Outputs require experimental validation."
)

PATHWAY_CAVEAT = (
    "Pathway enrichment is hypothesis support, not proof of toxicity. "
    "Direction is only reported when the method supports it."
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
        target_type="analysis",
        target_id=str(target_id),
        request_id=get_request_id(request),
        metadata=metadata,
    )


@router.post("/bulk-rna", response_model=AnalysisResponse, status_code=status.HTTP_200_OK)
def run_bulk_rna_analysis(
    project_id: uuid.UUID,
    body: BulkRnaAnalysisRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    n_genes = len(body.gene_ids)
    n_samples = len(body.samples)
    if len(body.counts) != n_genes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="counts row count must match gene_ids length",
        )
    for row in body.counts:
        if len(row) != n_samples:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="each counts row must match samples length",
            )

    frame = pd.DataFrame(
        body.counts, index=body.gene_ids, columns=[s.sample_id for s in body.samples]
    )
    sample_maps = [s.model_dump() for s in body.samples]
    result = analyze_bulk_rna(
        frame,
        sample_maps,
        design=body.design,
        matrix_kind=body.matrix_kind,
    )
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis.bulk_rna.run",
        target_id=project.id,
        request=request,
        metadata={
            "design": body.design,
            "matrix_kind": body.matrix_kind,
            "n_genes": n_genes,
            "n_samples": n_samples,
        },
    )
    session.commit()
    return AnalysisResponse(
        project_id=str(project.id),
        analysis_kind="bulk_rna",
        result=result,
        claim_boundary=CLAIM_BOUNDARY,
    )


@router.post("/pathways/ora", response_model=AnalysisResponse, status_code=status.HTTP_200_OK)
def run_pathway_ora(
    project_id: uuid.UUID,
    body: PathwayOraRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    result = analyze_pathways_ora(
        body.foreground,
        body.universe,
        filter_description=body.filter_description,
    )
    result["scientific_restriction"] = PATHWAY_CAVEAT
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis.pathway_ora.run",
        target_id=project.id,
        request=request,
        metadata={"n_foreground": len(body.foreground), "n_universe": len(body.universe)},
    )
    session.commit()
    return AnalysisResponse(
        project_id=str(project.id),
        analysis_kind="pathway_ora",
        result=result,
        claim_boundary=CLAIM_BOUNDARY,
    )


@router.post("/pathways/ranked", response_model=AnalysisResponse, status_code=status.HTTP_200_OK)
def run_pathway_ranked(
    project_id: uuid.UUID,
    body: PathwayRankedRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    if len(body.ranked_genes) != len(body.scores):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="ranked_genes and scores must have equal length",
        )
    result = analyze_pathways_ranked(body.ranked_genes, body.scores, body.universe)
    result["scientific_restriction"] = PATHWAY_CAVEAT
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis.pathway_ranked.run",
        target_id=project.id,
        request=request,
        metadata={"n_ranked": len(body.ranked_genes)},
    )
    session.commit()
    return AnalysisResponse(
        project_id=str(project.id),
        analysis_kind="pathway_ranked",
        result=result,
        claim_boundary=CLAIM_BOUNDARY,
    )


@router.post("/prioritization", response_model=AnalysisResponse, status_code=status.HTTP_200_OK)
def run_prioritization(
    project_id: uuid.UUID,
    body: PrioritizationRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    result = prioritize_molecular_safety(
        body.tissue_id,
        body.components,
        body.evidence_kinds,
        pathway_id=body.pathway_id,
        ood_status=body.ood_status,
        minimum_evidence_met=body.minimum_evidence_met,
    )
    interpretation = str(result.get("interpretation", ""))
    lowered = interpretation.lower()
    if any(
        token in lowered
        for token in ("toxicity probability", "clinical toxicity", "safety verdict", "is safe")
    ):
        result["interpretation"] = (
            "Higher molecular safety-prioritization score means higher priority for expert review — "
            "not greater toxicity or clinical risk."
        )
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis.prioritization.run",
        target_id=project.id,
        request=request,
        metadata={
            "tissue_id": body.tissue_id,
            "abstained": bool(result.get("abstained")),
            "config_version": str(result.get("config_version", "")),
        },
    )
    session.commit()
    return AnalysisResponse(
        project_id=str(project.id),
        analysis_kind="molecular_safety_prioritization",
        result=result,
        claim_boundary=CLAIM_BOUNDARY,
    )


@router.post("/recommendations", response_model=AnalysisResponse, status_code=status.HTTP_200_OK)
def run_recommendations(
    project_id: uuid.UUID,
    body: RecommendationRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> AnalysisResponse:
    project = require_project(
        session, principal, project_id, permission=Permission.ANALYSIS_RUN
    )
    result = recommend_next_experiments(body.context, constraints=body.constraints)
    _audit(
        session,
        principal=principal,
        organization_id=project.organization_id,
        action="analysis.recommendations.run",
        target_id=project.id,
        request=request,
        metadata={
            "abstained": bool(result.get("abstained")),
            "n_ranked": len(result.get("ranked", [])),
            "config_version": str(result.get("config_version", "")),
        },
    )
    session.commit()
    return AnalysisResponse(
        project_id=str(project.id),
        analysis_kind="experiment_recommendations",
        result=result,
        claim_boundary=CLAIM_BOUNDARY,
    )
