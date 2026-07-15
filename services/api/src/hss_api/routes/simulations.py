"""Transcriptomic simulation configuration and run APIs."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.config import Settings, get_settings
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.repositories.simulations import SimulationRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.schemas.simulation import (
    ArtifactRead,
    ExampleQueryResponse,
    IntegrationStatusResponse,
    ModelCapabilitiesRead,
    ModelInfoRead,
    ModelListResponse,
    ProvenanceRead,
    ProviderJobRead,
    SimulationCreate,
    SimulationRunListResponse,
    SimulationRunRead,
)
from hss_api.services.transcriptomic import build_provider, submit_simulation
from hss_api.storage.filesystem import LocalFilesystemStorage
from hss_scientific.transcriptomic.errors import ProviderError

router = APIRouter(tags=["simulations"])

GENERATED_WARNING = (
    "Generated transcriptomic data is model-estimated, not observed experimental "
    "measurements. Mock mode outputs are NEVER Synthesize Bio API responses."
)


def _settings() -> Settings:
    return get_settings()


@router.get("/integrations/transcriptomic", response_model=IntegrationStatusResponse)
def integration_status(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    settings: Settings = Depends(_settings),
) -> IntegrationStatusResponse:
    _ = principal
    mode = settings.transcriptomic_mode_label()
    return IntegrationStatusResponse(
        integration_enabled=settings.transcriptomic_generation_enabled,
        active_mode=mode,  # type: ignore[arg-type]
        credentials_configured=bool(settings.resolved_synthesize_api_key()),
        warning=GENERATED_WARNING
        if mode != "disabled"
        else "Transcriptomic generation integration is disabled.",
    )


@router.get(
    "/projects/{project_id}/simulations/models",
    response_model=ModelListResponse,
)
def list_simulation_models(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> ModelListResponse:
    require_project(session, principal, project_id, permission=Permission.SIMULATION_READ)
    mode = settings.transcriptomic_mode_label()
    if mode == "disabled":
        return ModelListResponse(
            items=[],
            active_mode="disabled",
            integration_enabled=False,
            warning="Transcriptomic generation integration is disabled.",
        )
    provider = build_provider(settings)
    items: list[ModelInfoRead] = []
    for model in provider.list_models():
        caps = provider.get_model_capabilities(model.model_id)
        items.append(
            ModelInfoRead(
                model_id=model.model_id,
                display_name=model.display_name,
                modality=model.modality,
                family=model.family,
                capabilities=ModelCapabilitiesRead(
                    model_id=caps.model_id,
                    family=caps.family,
                    modality=caps.modality,
                    supported_sampling_strategies=list(caps.supported_sampling_strategies),
                    supports_seed=caps.supports_seed,
                    supports_deterministic_latents=caps.supports_deterministic_latents,
                    supports_total_count=caps.supports_total_count,
                    supports_fixed_total_count=caps.supports_fixed_total_count,
                    supports_conditioning=caps.supports_conditioning,
                    requires_reference_counts=caps.requires_reference_counts,
                    documented_query_fields=list(caps.documented_query_fields),
                    notes=list(caps.notes),
                ),
            )
        )
    return ModelListResponse(
        items=items,
        active_mode=mode,  # type: ignore[arg-type]
        integration_enabled=True,
        warning=GENERATED_WARNING,
    )


@router.get(
    "/projects/{project_id}/simulations/models/{model_id}/example-query",
    response_model=ExampleQueryResponse,
)
def get_example_query(
    project_id: uuid.UUID,
    model_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> ExampleQueryResponse:
    require_project(session, principal, project_id, permission=Permission.SIMULATION_READ)
    try:
        provider = build_provider(settings)
        example = provider.get_example_query(model_id)
    except ProviderError as exc:
        raise not_found(exc.message) from exc
    return ExampleQueryResponse(
        model_id=model_id,
        example=example,
        active_mode=settings.transcriptomic_mode_label(),
    )


@router.get(
    "/projects/{project_id}/simulations",
    response_model=SimulationRunListResponse,
)
def list_simulations(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> SimulationRunListResponse:
    require_project(session, principal, project_id, permission=Permission.SIMULATION_READ)
    runs = SimulationRepository(session).list_runs_for_project(project_id)
    mode = settings.transcriptomic_mode_label()
    return SimulationRunListResponse(
        items=[serialize_run(r, active_mode=mode) for r in runs],
        active_mode=mode,
        integration_enabled=settings.transcriptomic_generation_enabled,
    )


@router.post(
    "/projects/{project_id}/simulations",
    response_model=SimulationRunRead,
    status_code=status.HTTP_201_CREATED,
)
def create_simulation(
    project_id: uuid.UUID,
    payload: SimulationCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> SimulationRunRead:
    project = require_project(
        session, principal, project_id, permission=Permission.SIMULATION_WRITE
    )
    try:
        run = submit_simulation(
            session,
            settings,
            project_id=project.id,
            organization_id=principal.organization_id,
            created_by=principal.user_id,
            model_id=payload.model_id,
            kind=payload.kind,
            query=payload.query,
            request_metadata=payload.request_metadata,
            expected_gene_order=payload.expected_gene_order,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from exc
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="simulation.create",
        target_type="simulation_run",
        target_id=str(run.id),
        request_id=get_request_id(request),
        metadata={
            "project_id": str(project.id),
            "model_id": run.model_id,
            "provider_mode": run.provider_mode,
            "request_hash": run.request_hash,
        },
    )
    return serialize_run(run, active_mode=settings.transcriptomic_mode_label())


@router.get(
    "/projects/{project_id}/simulations/{run_id}",
    response_model=SimulationRunRead,
)
def get_simulation(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> SimulationRunRead:
    require_project(session, principal, project_id, permission=Permission.SIMULATION_READ)
    run = SimulationRepository(session).get_run_in_project(run_id, project_id)
    if run is None:
        raise not_found("Simulation run not found")
    return serialize_run(run, active_mode=settings.transcriptomic_mode_label())


@router.get("/projects/{project_id}/simulations/{run_id}/artifacts/{artifact_id}/download")
def download_artifact(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    artifact_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
    settings: Settings = Depends(_settings),
) -> Response:
    require_project(session, principal, project_id, permission=Permission.SIMULATION_READ)
    run = SimulationRepository(session).get_run_in_project(run_id, project_id)
    if run is None:
        raise not_found("Simulation run not found")
    storage_key: str | None = None
    for art in (
        list(run.output_artifacts) + list(run.input_artifacts) + list(run.expression_artifacts)
    ):
        if art.id == artifact_id:
            storage_key = art.storage_key
            break
    if storage_key is None:
        raise not_found("Artifact not found")
    storage = LocalFilesystemStorage(settings.storage_local_path)
    try:
        data = storage.get_bytes(storage_key)
    except FileNotFoundError as exc:
        raise not_found("Artifact blob not found") from exc
    return Response(
        content=data,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{artifact_id}.json"',
            "X-Evidence-Kind": "generated",
        },
    )


def serialize_run(run: Any, *, active_mode: str) -> SimulationRunRead:
    prov_raw = dict(run.provenance or {})
    provenance = ProvenanceRead(
        model_id=str(prov_raw.get("model_id") or run.model_id),
        package_version=prov_raw.get("package_version") or run.package_version,
        request_hash=str(prov_raw.get("request_hash") or run.request_hash),
        provider_mode=str(prov_raw.get("provider_mode") or run.provider_mode),
        mode_label=prov_raw.get("mode_label") or run.mode_label,
        evidence_kind=str(prov_raw.get("evidence_kind") or run.evidence_kind),
        sampling_strategy=prov_raw.get("sampling_strategy"),
        seed=prov_raw.get("seed"),
        deterministic_latents=prov_raw.get("deterministic_latents"),
        conditioning=prov_raw.get("conditioning"),
        warning=prov_raw.get("warning") or run.warning,
        extras={
            k: v
            for k, v in prov_raw.items()
            if k
            not in {
                "model_id",
                "package_version",
                "request_hash",
                "provider_mode",
                "mode_label",
                "evidence_kind",
                "sampling_strategy",
                "seed",
                "deterministic_latents",
                "conditioning",
                "warning",
            }
        },
    )
    return SimulationRunRead(
        id=run.id,
        simulation_request_id=run.simulation_request_id,
        project_id=run.project_id,
        organization_id=run.organization_id,
        status=run.status,
        provider_mode=run.provider_mode,
        model_id=run.model_id,
        kind=run.request.kind if run.request else "baseline",
        package_version=run.package_version,
        mode_label=run.mode_label,
        evidence_kind=run.evidence_kind,
        warning=run.warning,
        error_message=run.error_message,
        request_hash=run.request_hash,
        started_at=run.started_at,
        finished_at=run.finished_at,
        latency_ms=run.latency_ms,
        provenance=provenance,
        provider_jobs=[
            ProviderJobRead(
                id=j.id,
                status=j.status,
                attempts=j.attempts,
                progress=j.progress,
                last_error=j.last_error,
                created_at=j.created_at,
                updated_at=j.updated_at,
            )
            for j in run.provider_jobs
        ],
        expression_artifacts=[
            ArtifactRead(
                id=a.id,
                content_hash=a.content_hash,
                storage_key=a.storage_key,
                gene_order=list(a.gene_order or []),
                n_samples=a.n_samples,
                n_genes=a.n_genes,
                mode_label=a.mode_label,
                evidence_kind=a.evidence_kind,
            )
            for a in run.expression_artifacts
        ],
        input_artifacts=[
            ArtifactRead(
                id=a.id,
                content_hash=a.content_hash,
                storage_key=a.storage_key,
                media_type=a.media_type,
            )
            for a in run.input_artifacts
        ],
        output_artifacts=[
            ArtifactRead(
                id=a.id,
                content_hash=a.content_hash,
                storage_key=a.storage_key,
                media_type=a.media_type,
                is_raw_provider_response=a.is_raw_provider_response,
            )
            for a in run.output_artifacts
        ],
        active_mode=active_mode,
        generated_data_warning=GENERATED_WARNING,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )
