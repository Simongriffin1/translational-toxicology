"""Transcriptomic generation orchestration (submit + execute)."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from typing import Any

from sqlalchemy.orm import Session

from hss_api.config import Settings
from hss_api.models.enums import SimulationRequestKind
from hss_api.models.simulation import SimulationRun
from hss_api.repositories.simulations import SimulationRepository
from hss_api.storage.filesystem import LocalFilesystemStorage
from hss_scientific.transcriptomic import (
    RequestKind,
    TranscriptomicGenerationProvider,
    TranscriptomicRequest,
    create_transcriptomic_provider,
)
from hss_scientific.transcriptomic.errors import (
    PermanentProviderError,
    ProviderError,
    RetryableProviderError,
)
from hss_scientific.transcriptomic.hashing import hash_request
from hss_scientific.transcriptomic.types import GenerationResult


def build_provider(settings: Settings) -> TranscriptomicGenerationProvider:
    return create_transcriptomic_provider(
        enabled=settings.transcriptomic_generation_enabled,
        mode=settings.transcriptomic_generation_mode,
        api_key=settings.resolved_synthesize_api_key(),
        timeout_seconds=settings.synthesize_timeout_seconds,
        max_retries=settings.synthesize_max_retries,
        mock_delay_seconds=settings.transcriptomic_mock_delay_seconds,
    )


def submit_simulation(
    session: Session,
    settings: Settings,
    *,
    project_id: uuid.UUID,
    organization_id: uuid.UUID,
    created_by: uuid.UUID,
    model_id: str,
    kind: str,
    query: dict[str, Any],
    request_metadata: dict[str, Any],
    expected_gene_order: list[str] | None,
) -> SimulationRun:
    mode = settings.transcriptomic_mode_label()
    if mode == "disabled":
        raise PermanentProviderError("transcriptomic generation integration is disabled")

    provider = build_provider(settings)
    request_kind = RequestKind(kind)
    tx_request = TranscriptomicRequest(
        model_id=model_id,
        kind=request_kind,
        query=query,
        request_metadata=request_metadata,
        expected_gene_order=tuple(expected_gene_order) if expected_gene_order else None,
        expected_counts_length=len(expected_gene_order) if expected_gene_order else None,
    )
    provider.validate_request(tx_request)

    request_hash = hash_request(
        {
            "model_id": model_id,
            "kind": kind,
            "query": query,
            "request_metadata": request_metadata,
        }
    )
    repo = SimulationRepository(session)
    sim_request = repo.create_request(
        project_id=project_id,
        organization_id=organization_id,
        created_by=created_by,
        model_id=model_id,
        kind=kind,
        query=query,
        request_metadata=request_metadata,
        request_hash=request_hash,
        provider_mode=mode,
        expected_gene_order=expected_gene_order,
    )
    run = repo.create_run(request=sim_request, provider_mode=mode)
    repo.enqueue_job(run=run)
    session.flush()
    if mode == "mock" and settings.transcriptomic_inline_execute:
        return execute_simulation_run(session, settings, run.id)
    loaded = repo.get_run_in_project(run.id, project_id)
    assert loaded is not None
    return loaded


def execute_simulation_run(
    session: Session, settings: Settings, run_id: uuid.UUID
) -> SimulationRun:
    from hss_api.models.simulation import SimulationRequest

    repo = SimulationRepository(session)
    run = repo.get_run_in_project_any(run_id)
    if run is None:
        raise PermanentProviderError(f"simulation run not found: {run_id}")
    provider_job = repo.get_provider_job_for_run(run.id)
    if provider_job is None:
        raise PermanentProviderError("provider job missing for simulation run")

    storage = LocalFilesystemStorage(settings.storage_local_path)
    provider = build_provider(settings)
    request = run.request
    if request is None:
        request = session.get(SimulationRequest, run.simulation_request_id)
    if request is None:
        raise PermanentProviderError("simulation request missing for run")
    tx_request = TranscriptomicRequest(
        model_id=request.model_id,
        kind=RequestKind(request.kind),
        query=dict(request.query),
        request_metadata=dict(request.request_metadata),
        expected_gene_order=tuple(request.expected_gene_order)
        if request.expected_gene_order
        else None,
        expected_counts_length=len(request.expected_gene_order)
        if request.expected_gene_order
        else None,
    )

    repo.mark_running(run, provider_job)
    session.flush()

    input_stored = storage.put_json(
        relative_key=f"simulations/{run.id}/input.json",
        payload={
            "model_id": request.model_id,
            "kind": request.kind,
            "query": request.query,
            "request_metadata": request.request_metadata,
            "request_hash": request.request_hash,
        },
    )
    repo.add_input_artifact(
        run=run,
        content_hash=input_stored.content_hash,
        storage_key=input_stored.storage_key,
    )

    try:
        result = _invoke(provider, tx_request)
    except RetryableProviderError as exc:
        # Bounded retries are inside the provider; surface as failed/timed_out here.
        timed_out = "timeout" in exc.message.lower()
        repo.mark_failed(run, provider_job, error_message=exc.message, timed_out=timed_out)
        session.flush()
        raise
    except ProviderError as exc:
        timed_out = "timeout" in exc.message.lower()
        repo.mark_failed(run, provider_job, error_message=exc.message, timed_out=timed_out)
        session.flush()
        raise

    raw_stored = storage.put_json(
        relative_key=f"simulations/{run.id}/raw_provider.json",
        payload=result.raw_response,
    )
    repo.add_output_artifact(
        run=run,
        content_hash=raw_stored.content_hash,
        storage_key=raw_stored.storage_key,
        is_raw_provider_response=True,
    )
    expression_payload = {
        "gene_order": list(result.gene_order),
        "expression": result.expression,
        "metadata": result.metadata,
        "mode_label": result.mode_label.value,
        "evidence_kind": result.evidence_kind,
        "warning": result.warning,
    }
    expr_stored = storage.put_json(
        relative_key=f"simulations/{run.id}/expression.json",
        payload=expression_payload,
    )
    repo.add_expression_artifact(
        run=run,
        content_hash=expr_stored.content_hash,
        storage_key=expr_stored.storage_key,
        gene_order=list(result.gene_order),
        n_samples=len(result.expression),
        n_genes=len(result.gene_order),
        mode_label=result.mode_label.value,
    )
    normalized_out = storage.put_json(
        relative_key=f"simulations/{run.id}/normalized.json",
        payload=_result_dict(result),
    )
    repo.add_output_artifact(
        run=run,
        content_hash=normalized_out.content_hash,
        storage_key=normalized_out.storage_key,
        is_raw_provider_response=False,
    )

    provenance = {
        "model_id": result.model_id,
        "package_version": result.package_version,
        "request_hash": result.request_hash,
        "provider_mode": provider.active_mode(),
        "mode_label": result.mode_label.value,
        "evidence_kind": result.evidence_kind,
        "sampling_strategy": result.sampling_strategy,
        "seed": result.seed,
        "deterministic_latents": result.deterministic_latents,
        "conditioning": result.conditioning,
        "warning": result.warning,
        "input_artifact_hash": input_stored.content_hash,
        "raw_output_artifact_hash": raw_stored.content_hash,
        "expression_artifact_hash": expr_stored.content_hash,
    }
    repo.mark_succeeded(
        run,
        provider_job,
        package_version=result.package_version,
        mode_label=result.mode_label.value,
        warning=result.warning,
        latency_ms=result.latency_ms,
        provenance=provenance,
    )
    session.flush()
    session.expire_all()
    loaded = repo.get_run_in_project(run.id, run.project_id)
    assert loaded is not None
    return loaded


def _invoke(
    provider: TranscriptomicGenerationProvider, request: TranscriptomicRequest
) -> GenerationResult:
    if request.kind == RequestKind.BASELINE:
        return provider.generate_baseline(request)
    if request.kind == RequestKind.REFERENCE_CONDITIONED:
        return provider.generate_reference_conditioned(request)
    if request.kind == RequestKind.PREDICT_METADATA:
        return provider.predict_metadata(request)
    raise PermanentProviderError(f"unsupported kind: {request.kind}")


def _result_dict(result: GenerationResult) -> dict[str, Any]:
    payload = asdict(result)
    payload["mode_label"] = result.mode_label.value
    payload["gene_order"] = list(result.gene_order)
    return payload


def kind_enum_values() -> tuple[str, ...]:
    return tuple(k.value for k in SimulationRequestKind)
