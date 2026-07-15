"""Evidence and dataset repositories."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from hss_api.models.enums import (
    DatasetValidationStatus,
    DatasetVersionStatus,
    IngestFileKind,
)
from hss_api.models.evidence import (
    DataQualityIssue,
    Dataset,
    DatasetFile,
    DatasetVersion,
    DataTransformation,
    EvidenceRecord,
    FileArtifact,
    Sample,
)
from hss_api.schemas.evidence import DatasetCreate, EvidenceCreate


class EvidenceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_project(self, project_id: uuid.UUID) -> list[EvidenceRecord]:
        stmt = (
            select(EvidenceRecord)
            .where(EvidenceRecord.project_id == project_id)
            .order_by(EvidenceRecord.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def get_in_project(
        self, evidence_id: uuid.UUID, project_id: uuid.UUID
    ) -> EvidenceRecord | None:
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.id == evidence_id,
            EvidenceRecord.project_id == project_id,
        )
        return self._session.scalars(stmt).first()

    def create(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        data: EvidenceCreate,
    ) -> EvidenceRecord:
        record = EvidenceRecord(
            project_id=project_id,
            organization_id=organization_id,
            evidence_type=data.evidence_type.value,
            claim_nature=data.claim_nature.value,
            title=data.title,
            summary=data.summary,
            source_uri=data.source_uri,
            citation=data.citation,
            dataset_id=data.dataset_id,
            provenance_json={
                "claim_nature": data.claim_nature.value,
                "evidence_type": data.evidence_type.value,
                "source": "user_registration",
            },
            created_by=created_by,
        )
        self._session.add(record)
        self._session.flush()
        return record


class DatasetRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_project(self, project_id: uuid.UUID) -> list[Dataset]:
        stmt = (
            select(Dataset)
            .where(Dataset.project_id == project_id)
            .options(selectinload(Dataset.versions))
            .order_by(Dataset.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def get_in_project(self, dataset_id: uuid.UUID, project_id: uuid.UUID) -> Dataset | None:
        stmt = (
            select(Dataset)
            .where(Dataset.id == dataset_id, Dataset.project_id == project_id)
            .options(
                selectinload(Dataset.versions)
                .selectinload(DatasetVersion.files)
                .selectinload(DatasetFile.file_artifact),
                selectinload(Dataset.versions).selectinload(DatasetVersion.quality_issues),
                selectinload(Dataset.versions).selectinload(DatasetVersion.transformations),
                selectinload(Dataset.versions).selectinload(DatasetVersion.samples),
            )
        )
        return self._session.scalars(stmt).first()

    def get_version_in_project(
        self,
        *,
        dataset_id: uuid.UUID,
        version_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> DatasetVersion | None:
        dataset = self.get_in_project(dataset_id, project_id)
        if dataset is None:
            return None
        for version in dataset.versions:
            if version.id == version_id:
                return version
        return None

    def create_with_version(
        self,
        *,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        data: DatasetCreate,
    ) -> tuple[Dataset, DatasetVersion]:
        dataset = Dataset(
            project_id=project_id,
            organization_id=organization_id,
            name=data.name,
            description=data.description,
            claim_nature=data.claim_nature.value,
            evidence_type=data.evidence_type.value,
            created_by=created_by,
        )
        self._session.add(dataset)
        self._session.flush()
        version = DatasetVersion(
            dataset_id=dataset.id,
            version_number=1,
            status=DatasetVersionStatus.DRAFT.value,
            validation_status=DatasetValidationStatus.PENDING.value,
            provenance_json={
                "claim_nature": data.claim_nature.value,
                "evidence_type": data.evidence_type.value,
                "method": "dataset_upload_wizard",
                "method_version": "phase4-mvp",
            },
            created_by=created_by,
        )
        self._session.add(version)
        self._session.flush()
        dataset.versions.append(version)
        return dataset, version

    def create_file_artifact(
        self,
        *,
        organization_id: uuid.UUID,
        storage_key: str,
        content_hash: str,
        original_filename: str,
        safe_filename: str,
        content_type: str | None,
        size_bytes: int,
        created_by: uuid.UUID,
    ) -> FileArtifact:
        artifact = FileArtifact(
            organization_id=organization_id,
            storage_key=storage_key,
            content_hash=content_hash,
            original_filename=original_filename,
            safe_filename=safe_filename,
            content_type=content_type,
            size_bytes=size_bytes,
            immutable=True,
            soft_deleted=False,
            created_by=created_by,
        )
        self._session.add(artifact)
        self._session.flush()
        return artifact

    def attach_file(
        self,
        version: DatasetVersion,
        *,
        artifact: FileArtifact,
        file_kind: IngestFileKind,
    ) -> DatasetFile:
        dataset_file = DatasetFile(
            dataset_version_id=version.id,
            file_artifact_id=artifact.id,
            file_kind=file_kind.value,
        )
        self._session.add(dataset_file)
        self._session.flush()
        return dataset_file

    def replace_quality_issues(
        self,
        version: DatasetVersion,
        issues: list[dict[str, Any]],
    ) -> None:
        for existing in list(version.quality_issues):
            self._session.delete(existing)
        self._session.flush()
        for issue in issues:
            row = DataQualityIssue(
                dataset_version_id=version.id,
                code=str(issue["code"]),
                severity=str(issue["severity"]),
                message=str(issue["message"]),
                details_json=dict(issue.get("details") or {}),
            )
            self._session.add(row)
        self._session.flush()

    def apply_validation_result(
        self,
        version: DatasetVersion,
        *,
        validation_status: DatasetValidationStatus,
        orientation_inferred: str | None,
        orientation_confidence: float | None,
        orientation_rationale: str | None,
        n_samples: int | None,
        n_genes: int | None,
        sample_ids: list[str],
        gene_preview: list[str],
        issues: list[dict[str, Any]],
        content_hash: str | None,
    ) -> None:
        version.validation_status = validation_status.value
        version.orientation_inferred = orientation_inferred
        version.orientation_confidence = orientation_confidence
        version.orientation_rationale = orientation_rationale
        version.n_samples = n_samples
        version.n_genes = n_genes
        if validation_status == DatasetValidationStatus.FAILED:
            version.status = DatasetVersionStatus.REJECTED.value
        elif validation_status in {
            DatasetValidationStatus.PASSED,
            DatasetValidationStatus.PASSED_WITH_FLAGS,
        }:
            version.status = DatasetVersionStatus.VALIDATED.value

        provenance = dict(version.provenance_json or {})
        if content_hash:
            hashes = list(provenance.get("input_hashes") or [])
            if content_hash not in hashes:
                hashes.append(content_hash)
            provenance["input_hashes"] = hashes
        provenance["validation_status"] = validation_status.value
        provenance["sample_preview"] = sample_ids[:50]
        provenance["gene_preview"] = gene_preview[:50]
        version.provenance_json = provenance

        self.replace_quality_issues(version, issues)

        # Refresh sample preview rows
        for existing in list(version.samples):
            self._session.delete(existing)
        self._session.flush()
        for sample_id in sample_ids:
            self._session.add(Sample(dataset_version_id=version.id, sample_id=sample_id))
        self._session.flush()

        step = DataTransformation(
            dataset_version_id=version.id,
            step_name="ingest_validate",
            step_version="1",
            parameters_json={
                "orientation_inferred": orientation_inferred,
                "orientation_confidence": orientation_confidence,
            },
            input_hash=content_hash,
            output_hash=content_hash,
        )
        self._session.add(step)
        self._session.flush()

    def latest_version(self, dataset: Dataset) -> DatasetVersion | None:
        if not dataset.versions:
            return None
        return max(dataset.versions, key=lambda v: v.version_number)
