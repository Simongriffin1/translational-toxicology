"""Evidence list/create and dataset upload wizard routes."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from pathlib import PurePosixPath

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.orm import Session

from hss_scientific.ingest.pipeline import build_storage_key, validate_upload
from hss_scientific.ingest.security import content_hash_bytes, safe_generated_filename
from hss_scientific.ingest.types import IngestFileKind as SciIngestFileKind
from hss_scientific.ingest.types import ValidationStatus as SciValidationStatus

from hss_api.auth.deps import get_current_principal
from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.db.session import get_db
from hss_api.middleware.request_id import get_request_id
from hss_api.models.enums import (
    DatasetValidationStatus,
    DatasetVersionStatus,
    IngestFileKind,
)
from hss_api.policies.authorization import Permission
from hss_api.repositories.audit import AuditRepository
from hss_api.repositories.evidence import DatasetRepository, EvidenceRepository
from hss_api.routes.project_access import not_found, require_project
from hss_api.schemas.evidence import (
    DatasetCreate,
    DatasetListResponse,
    DatasetRead,
    DatasetVersionRead,
    DatasetWizardCreateResponse,
    EvidenceCreate,
    EvidenceListResponse,
    EvidenceRead,
    PreviewResponse,
    ProblemsResponse,
    ProvenanceResponse,
    QualityIssueRead,
    UploadFileResponse,
    ValidationStatusResponse,
)
from hss_api.storage import get_object_storage

router = APIRouter(prefix="/projects/{project_id}", tags=["evidence-datasets"])


def _serialize_evidence(record: object) -> EvidenceRead:
    return EvidenceRead.model_validate(
        {
            "id": record.id,  # type: ignore[attr-defined]
            "project_id": record.project_id,  # type: ignore[attr-defined]
            "organization_id": record.organization_id,  # type: ignore[attr-defined]
            "evidence_type": record.evidence_type,  # type: ignore[attr-defined]
            "claim_nature": record.claim_nature,  # type: ignore[attr-defined]
            "title": record.title,  # type: ignore[attr-defined]
            "summary": record.summary,  # type: ignore[attr-defined]
            "source_uri": record.source_uri,  # type: ignore[attr-defined]
            "citation": record.citation,  # type: ignore[attr-defined]
            "dataset_id": record.dataset_id,  # type: ignore[attr-defined]
            "file_artifact_id": record.file_artifact_id,  # type: ignore[attr-defined]
            "provenance": record.provenance_json or {},  # type: ignore[attr-defined]
            "created_at": record.created_at,  # type: ignore[attr-defined]
        }
    )


def _serialize_version(version: object) -> DatasetVersionRead:
    return DatasetVersionRead.model_validate(
        {
            "id": version.id,  # type: ignore[attr-defined]
            "dataset_id": version.dataset_id,  # type: ignore[attr-defined]
            "version_number": version.version_number,  # type: ignore[attr-defined]
            "status": version.status,  # type: ignore[attr-defined]
            "validation_status": version.validation_status,  # type: ignore[attr-defined]
            "orientation_inferred": version.orientation_inferred,  # type: ignore[attr-defined]
            "orientation_confidence": version.orientation_confidence,  # type: ignore[attr-defined]
            "orientation_rationale": version.orientation_rationale,  # type: ignore[attr-defined]
            "n_samples": version.n_samples,  # type: ignore[attr-defined]
            "n_genes": version.n_genes,  # type: ignore[attr-defined]
            "provenance": version.provenance_json or {},  # type: ignore[attr-defined]
            "created_at": version.created_at,  # type: ignore[attr-defined]
        }
    )


def _serialize_dataset(dataset: object, repo: DatasetRepository) -> DatasetRead:
    latest = repo.latest_version(dataset)  # type: ignore[arg-type]
    return DatasetRead.model_validate(
        {
            "id": dataset.id,  # type: ignore[attr-defined]
            "project_id": dataset.project_id,  # type: ignore[attr-defined]
            "organization_id": dataset.organization_id,  # type: ignore[attr-defined]
            "name": dataset.name,  # type: ignore[attr-defined]
            "description": dataset.description,  # type: ignore[attr-defined]
            "claim_nature": dataset.claim_nature,  # type: ignore[attr-defined]
            "evidence_type": dataset.evidence_type,  # type: ignore[attr-defined]
            "latest_version": _serialize_version(latest) if latest else None,
            "created_at": dataset.created_at,  # type: ignore[attr-defined]
        }
    )


def _map_validation_status(status_value: SciValidationStatus) -> DatasetValidationStatus:
    return DatasetValidationStatus(status_value.value)


def _issue_reads(issues: Sequence[object]) -> list[QualityIssueRead]:
    reads: list[QualityIssueRead] = []
    for i in issues:
        if isinstance(i, dict):
            code = str(i.get("code", ""))
            severity = str(i.get("severity", "flag"))
            message = str(i.get("message", ""))
            details = i.get("details") if isinstance(i.get("details"), dict) else {}
            issue_id = i.get("id", uuid.uuid4())
        else:
            code = str(getattr(i, "code", ""))
            severity = str(getattr(i, "severity", "flag"))
            message = str(getattr(i, "message", ""))
            details = getattr(i, "details_json", None) or getattr(i, "details", None) or {}
            issue_id = getattr(i, "id", uuid.uuid4())
        reads.append(
            QualityIssueRead.model_validate(
                {
                    "id": issue_id,
                    "code": code,
                    "severity": severity,
                    "message": message,
                    "details": details if isinstance(details, dict) else {},
                }
            )
        )
    return reads


@router.get("/evidence", response_model=EvidenceListResponse)
def list_evidence(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> EvidenceListResponse:
    require_project(session, principal, project_id, permission=Permission.EVIDENCE_READ)
    items = EvidenceRepository(session).list_for_project(project_id)
    return EvidenceListResponse(items=[_serialize_evidence(e) for e in items])


@router.post("/evidence", response_model=EvidenceRead, status_code=status.HTTP_201_CREATED)
def create_evidence(
    project_id: uuid.UUID,
    payload: EvidenceCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> EvidenceRead:
    project = require_project(session, principal, project_id, permission=Permission.EVIDENCE_WRITE)
    record = EvidenceRepository(session).create(
        project_id=project.id,
        organization_id=principal.organization_id,
        created_by=principal.user_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="evidence.create",
        target_type="evidence_record",
        target_id=str(record.id),
        request_id=get_request_id(request),
        metadata={
            "project_id": str(project.id),
            "evidence_type": record.evidence_type,
            "claim_nature": record.claim_nature,
        },
    )
    return _serialize_evidence(record)


@router.get("/evidence/{evidence_id}", response_model=EvidenceRead)
def get_evidence(
    project_id: uuid.UUID,
    evidence_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> EvidenceRead:
    require_project(session, principal, project_id, permission=Permission.EVIDENCE_READ)
    record = EvidenceRepository(session).get_in_project(evidence_id, project_id)
    if record is None:
        raise not_found("Evidence not found")
    return _serialize_evidence(record)


@router.get("/datasets", response_model=DatasetListResponse)
def list_datasets(
    project_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> DatasetListResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    repo = DatasetRepository(session)
    items = repo.list_for_project(project_id)
    return DatasetListResponse(items=[_serialize_dataset(d, repo) for d in items])


@router.post(
    "/datasets/wizard",
    response_model=DatasetWizardCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset_wizard(
    project_id: uuid.UUID,
    payload: DatasetCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> DatasetWizardCreateResponse:
    project = require_project(session, principal, project_id, permission=Permission.DATASET_WRITE)
    repo = DatasetRepository(session)
    dataset, version = repo.create_with_version(
        project_id=project.id,
        organization_id=principal.organization_id,
        created_by=principal.user_id,
        data=payload,
    )
    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="dataset.create",
        target_type="dataset",
        target_id=str(dataset.id),
        request_id=get_request_id(request),
        metadata={
            "project_id": str(project.id),
            "claim_nature": dataset.claim_nature,
            "version_id": str(version.id),
        },
    )
    return DatasetWizardCreateResponse(
        dataset=_serialize_dataset(dataset, repo),
        version=_serialize_version(version),
    )


@router.post(
    "/datasets/{dataset_id}/versions/{version_id}/files",
    response_model=UploadFileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_dataset_file(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    request: Request,
    file_kind: str = Form(...),
    file: UploadFile = File(...),
    metadata_file: UploadFile | None = File(None),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> UploadFileResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_WRITE)
    repo = DatasetRepository(session)
    version = repo.get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")

    try:
        kind = IngestFileKind(file_kind)
    except ValueError as exc:
        raise not_found(f"Unsupported file_kind: {file_kind}") from exc

    data = await file.read()
    filename = file.filename or "upload.bin"
    mime = file.content_type
    meta_bytes: bytes | None = None
    meta_name: str | None = None
    if metadata_file is not None:
        meta_bytes = await metadata_file.read()
        meta_name = metadata_file.filename or "metadata.csv"

    sci_kind = SciIngestFileKind(kind.value)
    result = validate_upload(
        filename=filename,
        data=data,
        declared_mime=mime,
        file_kind=sci_kind,
        expression_data=data if kind == IngestFileKind.BULK_EXPRESSION else None,
        expression_filename=filename if kind == IngestFileKind.BULK_EXPRESSION else None,
        metadata_data=meta_bytes,
        metadata_filename=meta_name,
    )

    digest = result.content_hash or content_hash_bytes(data)
    safe_name = safe_generated_filename(
        original_name=PurePosixPath(filename).name,
        content_hash=digest,
        extension=PurePosixPath(filename).suffix.lower() or ".bin",
    )
    storage_key = build_storage_key(
        organization_id=str(principal.organization_id),
        content_hash=digest,
        original_name=filename,
    )
    storage = get_object_storage()
    # Only persist when not rejected for path traversal / empty / malware etc.
    rejected_hard = any(
        i.code in {"path_traversal", "empty_file", "malware_detected", "invalid_extension"}
        for i in result.issues
    )
    artifact = None
    dataset_file = None
    if not rejected_hard:
        try:
            storage.put_bytes(storage_key, data, content_type=mime, overwrite=False)
        except FileExistsError:
            pass  # content-addressed collide is fine
        artifact = repo.create_file_artifact(
            organization_id=principal.organization_id,
            storage_key=storage_key,
            content_hash=digest,
            original_filename=PurePosixPath(filename).name,
            safe_filename=safe_name,
            content_type=mime,
            size_bytes=len(data),
            created_by=principal.user_id,
        )
        dataset_file = repo.attach_file(version, artifact=artifact, file_kind=kind)

    if meta_bytes is not None and meta_name and not rejected_hard:
        meta_digest = content_hash_bytes(meta_bytes)
        meta_key = build_storage_key(
            organization_id=str(principal.organization_id),
            content_hash=meta_digest,
            original_name=meta_name,
        )
        try:
            storage.put_bytes(meta_key, meta_bytes, content_type="text/csv", overwrite=False)
        except FileExistsError:
            pass
        meta_artifact = repo.create_file_artifact(
            organization_id=principal.organization_id,
            storage_key=meta_key,
            content_hash=meta_digest,
            original_filename=PurePosixPath(meta_name).name,
            safe_filename=safe_generated_filename(
                original_name=meta_name,
                content_hash=meta_digest,
                extension=PurePosixPath(meta_name).suffix.lower() or ".csv",
            ),
            content_type="text/csv",
            size_bytes=len(meta_bytes),
            created_by=principal.user_id,
        )
        repo.attach_file(version, artifact=meta_artifact, file_kind=IngestFileKind.SAMPLE_METADATA)

    mapped_status = _map_validation_status(result.status)
    orientation = result.orientation
    repo.apply_validation_result(
        version,
        validation_status=mapped_status,
        orientation_inferred=orientation.inferred.value if orientation else None,
        orientation_confidence=orientation.confidence if orientation else None,
        orientation_rationale=orientation.rationale if orientation else None,
        n_samples=result.n_samples,
        n_genes=result.n_genes,
        sample_ids=list(result.sample_preview),
        gene_preview=list(result.gene_preview),
        issues=[i.to_dict() for i in result.issues],
        content_hash=digest,
    )

    AuditRepository(session).record(
        actor_user_id=principal.user_id,
        organization_id=principal.organization_id,
        action="dataset.upload_file",
        target_type="dataset_version",
        target_id=str(version.id),
        request_id=get_request_id(request),
        metadata={
            "dataset_id": str(dataset_id),
            "file_kind": kind.value,
            "content_hash": digest,
            "validation_status": mapped_status.value,
            "size_bytes": len(data),
        },
    )

    issue_payload = [
        {
            "id": uuid.uuid4(),
            "code": i.code,
            "severity": i.severity.value,
            "message": i.message,
            "details": i.details,
        }
        for i in result.issues
    ]
    return UploadFileResponse(
        dataset_file_id=dataset_file.id if dataset_file else uuid.uuid4(),
        file_artifact_id=artifact.id if artifact else uuid.uuid4(),
        file_kind=kind,
        content_hash=digest,
        validation_status=mapped_status,
        issues=_issue_reads(issue_payload),
    )


@router.get(
    "/datasets/{dataset_id}/versions/{version_id}/validation",
    response_model=ValidationStatusResponse,
)
def get_validation_status(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ValidationStatusResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    repo = DatasetRepository(session)
    version = repo.get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")
    return ValidationStatusResponse(
        dataset_id=dataset_id,
        version_id=version.id,
        validation_status=DatasetValidationStatus(version.validation_status),
        status=DatasetVersionStatus(version.status),
        orientation_inferred=version.orientation_inferred,
        orientation_confidence=version.orientation_confidence,
        orientation_rationale=version.orientation_rationale,
        n_samples=version.n_samples,
        n_genes=version.n_genes,
        issues=_issue_reads(list(version.quality_issues)),
    )


@router.get(
    "/datasets/{dataset_id}/versions/{version_id}/problems",
    response_model=ProblemsResponse,
)
def get_problems(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProblemsResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    version = DatasetRepository(session).get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")
    return ProblemsResponse(items=_issue_reads(list(version.quality_issues)))


@router.get(
    "/datasets/{dataset_id}/versions/{version_id}/preview/samples",
    response_model=PreviewResponse,
)
def preview_samples(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> PreviewResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    version = DatasetRepository(session).get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")
    samples = [s.sample_id for s in version.samples]
    return PreviewResponse(items=samples, total=version.n_samples)


@router.get(
    "/datasets/{dataset_id}/versions/{version_id}/preview/genes",
    response_model=PreviewResponse,
)
def preview_genes(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> PreviewResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    version = DatasetRepository(session).get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")
    genes = list((version.provenance_json or {}).get("gene_preview") or [])
    return PreviewResponse(items=genes[:50], total=version.n_genes)


@router.get(
    "/datasets/{dataset_id}/versions/{version_id}/provenance",
    response_model=ProvenanceResponse,
)
def get_provenance(
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProvenanceResponse:
    require_project(session, principal, project_id, permission=Permission.DATASET_READ)
    repo = DatasetRepository(session)
    dataset = repo.get_in_project(dataset_id, project_id)
    if dataset is None:
        raise not_found("Dataset not found")
    version = repo.get_version_in_project(
        dataset_id=dataset_id, version_id=version_id, project_id=project_id
    )
    if version is None:
        raise not_found("Dataset version not found")
    file_hashes = [
        f.file_artifact.content_hash for f in version.files if f.file_artifact is not None
    ]
    transformations = [
        {
            "step_name": t.step_name,
            "step_version": t.step_version,
            "parameters": t.parameters_json,
            "input_hash": t.input_hash,
            "output_hash": t.output_hash,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in version.transformations
    ]
    return ProvenanceResponse(
        dataset_id=dataset.id,
        version_id=version.id,
        claim_nature=dataset.claim_nature,  # type: ignore[arg-type]
        evidence_type=dataset.evidence_type,  # type: ignore[arg-type]
        provenance=version.provenance_json or {},
        transformations=transformations,
        file_hashes=file_hashes,
    )
