"""Load validated DatasetVersion expression + metadata into DE-ready frames."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session, selectinload

from hss_scientific.ingest.parsers.tabular import parse_tabular
from hss_scientific.ingest.types import ValidationSeverity

from hss_api.models.enums import DatasetValidationStatus, IngestFileKind
from hss_api.models.evidence import Dataset, DatasetFile, DatasetVersion
from hss_api.storage import get_object_storage


class DatasetLoaderError(ValueError):
    """Fail-closed errors when a dataset cannot be loaded for real analysis."""

    def __init__(self, message: str, *, category: str = "dataset_load") -> None:
        super().__init__(message)
        self.category = category


ALLOWED_VALIDATION = {
    DatasetValidationStatus.PASSED.value,
    DatasetValidationStatus.PASSED_WITH_FLAGS.value,
}


@dataclass
class LoadedDatasetBundle:
    """Expression matrix (genes × samples) plus DE sample maps and hash provenance."""

    counts: pd.DataFrame
    samples: list[dict[str, str]]
    content_hashes: list[str] = field(default_factory=list)
    dataset_version_id: str = ""
    orientation: str = ""
    n_genes: int = 0
    n_samples: int = 0
    sample_include_applied: list[str] = field(default_factory=list)
    sample_exclude_applied: list[str] = field(default_factory=list)
    original_group_labels: dict[str, str] = field(default_factory=dict)


def load_dataset_version_for_analysis(
    session: Session,
    *,
    organization_id: uuid.UUID,
    dataset_version_id: uuid.UUID,
    configuration: dict[str, Any],
) -> LoadedDatasetBundle:
    """Rehydrate a validated DatasetVersion into counts + sample maps for engines."""
    version = _get_version(session, organization_id, dataset_version_id)
    if version.validation_status not in ALLOWED_VALIDATION:
        raise DatasetLoaderError(
            f"DatasetVersion {dataset_version_id} validation_status="
            f"{version.validation_status!r}; require passed or passed_with_flags",
            category="validation_status",
        )
    orientation = version.orientation_inferred or ""
    if orientation not in {"genes_as_rows", "samples_as_rows"}:
        raise DatasetLoaderError(
            f"DatasetVersion {dataset_version_id} has unresolved orientation "
            f"{orientation!r}; refuse silent transpose",
            category="orientation",
        )

    expr_file, meta_file = _require_files(version)
    storage = get_object_storage()
    expr_bytes = storage.get_bytes(expr_file.file_artifact.storage_key)
    meta_bytes = storage.get_bytes(meta_file.file_artifact.storage_key)
    hashes = [
        expr_file.file_artifact.content_hash,
        meta_file.file_artifact.content_hash,
    ]

    expr_parsed, expr_issues = parse_tabular(
        expr_bytes, filename=expr_file.file_artifact.original_filename or "expression.csv"
    )
    if expr_parsed is None or any(i.severity == ValidationSeverity.REJECT for i in expr_issues):
        raise DatasetLoaderError(
            f"Failed to parse expression artifact for {dataset_version_id}",
            category="parse",
        )
    meta_parsed, meta_issues = parse_tabular(
        meta_bytes, filename=meta_file.file_artifact.original_filename or "metadata.csv"
    )
    if meta_parsed is None or any(i.severity == ValidationSeverity.REJECT for i in meta_issues):
        raise DatasetLoaderError(
            f"Failed to parse sample metadata artifact for {dataset_version_id}",
            category="parse",
        )

    counts = _tabular_to_counts(
        list(expr_parsed.headers),
        [list(r) for r in expr_parsed.rows],
        orientation,
    )
    sample_id_col = str(configuration.get("sample_id_column") or "sample_id")
    group_col = str(configuration.get("group_column") or "group")
    batch_col = configuration.get("batch_column")
    evidence_col = configuration.get("evidence_kind_column")
    treatment = str(configuration.get("treatment_group") or "treated")
    comparator = str(configuration.get("comparator_group") or "control")
    include = [str(x) for x in (configuration.get("sample_include") or [])]
    exclude = [str(x) for x in (configuration.get("sample_exclude") or [])]

    meta_by_id = _parse_metadata_rows(
        list(meta_parsed.headers),
        [list(r) for r in meta_parsed.rows],
        sample_id_col=sample_id_col,
        group_col=group_col,
        batch_col=str(batch_col) if batch_col else None,
        evidence_col=str(evidence_col) if evidence_col else None,
    )

    sample_ids = [str(c) for c in counts.columns.astype(str)]
    if include:
        keep = set(include)
        sample_ids = [s for s in sample_ids if s in keep]
    if exclude:
        drop = set(exclude)
        sample_ids = [s for s in sample_ids if s not in drop]
    if not sample_ids:
        raise DatasetLoaderError("No samples remain after include/exclude filters", category="design")

    missing_meta = [s for s in sample_ids if s not in meta_by_id]
    if missing_meta:
        raise DatasetLoaderError(
            f"Sample metadata missing for: {', '.join(missing_meta[:10])}",
            category="sample_metadata",
        )

    missing_in_matrix = [s for s in sample_ids if s not in set(counts.columns.astype(str))]
    if missing_in_matrix:
        raise DatasetLoaderError(
            f"Samples not in expression matrix: {', '.join(missing_in_matrix[:10])}",
            category="sample_metadata",
        )

    counts = counts.loc[:, sample_ids]
    samples: list[dict[str, str]] = []
    original_groups: dict[str, str] = {}
    for sid in sample_ids:
        row = meta_by_id[sid]
        original_group = row["group"]
        original_groups[sid] = original_group
        if original_group == treatment:
            engine_group = "treated"
        elif original_group == comparator:
            engine_group = "control"
        else:
            raise DatasetLoaderError(
                f"Sample {sid} group={original_group!r} is neither treatment "
                f"({treatment!r}) nor comparator ({comparator!r})",
                category="design",
            )
        sample: dict[str, str] = {
            "sample_id": sid,
            "group": engine_group,
            "evidence_kind": row.get("evidence_kind") or "observed",
        }
        if row.get("batch"):
            sample["batch"] = row["batch"]
        samples.append(sample)

    return LoadedDatasetBundle(
        counts=counts,
        samples=samples,
        content_hashes=hashes,
        dataset_version_id=str(dataset_version_id),
        orientation=orientation,
        n_genes=int(counts.shape[0]),
        n_samples=int(counts.shape[1]),
        sample_include_applied=include,
        sample_exclude_applied=exclude,
        original_group_labels=original_groups,
    )


def _get_version(
    session: Session,
    organization_id: uuid.UUID,
    dataset_version_id: uuid.UUID,
) -> DatasetVersion:
    from sqlalchemy import select

    stmt = (
        select(DatasetVersion)
        .options(
            selectinload(DatasetVersion.files).selectinload(DatasetFile.file_artifact),
            selectinload(DatasetVersion.dataset),
        )
        .where(DatasetVersion.id == dataset_version_id)
    )
    version = session.scalars(stmt).first()
    if version is None:
        raise DatasetLoaderError(
            f"DatasetVersion {dataset_version_id} not found",
            category="not_found",
        )
    dataset: Dataset = version.dataset
    if dataset.organization_id != organization_id:
        raise DatasetLoaderError(
            f"DatasetVersion {dataset_version_id} not in organization",
            category="org_isolation",
        )
    return version


def _require_files(version: DatasetVersion) -> tuple[DatasetFile, DatasetFile]:
    expr: DatasetFile | None = None
    meta: DatasetFile | None = None
    for f in version.files or []:
        if f.file_kind == IngestFileKind.BULK_EXPRESSION.value:
            expr = f
        elif f.file_kind == IngestFileKind.SAMPLE_METADATA.value:
            meta = f
    if expr is None or expr.file_artifact is None:
        raise DatasetLoaderError("Missing bulk_expression file artifact", category="missing_file")
    if meta is None or meta.file_artifact is None:
        raise DatasetLoaderError("Missing sample_metadata file artifact", category="missing_file")
    return expr, meta


def _tabular_to_counts(
    headers: list[str],
    rows: list[list[str]],
    orientation: str,
) -> pd.DataFrame:
    if not headers or not rows:
        raise DatasetLoaderError("Expression table is empty", category="parse")
    if orientation == "genes_as_rows":
        gene_ids = [r[0] for r in rows]
        sample_ids = headers[1:]
        data = []
        for r in rows:
            data.append([_to_number(v) for v in r[1:]])
        frame = pd.DataFrame(data, index=gene_ids, columns=sample_ids)
    else:
        sample_ids = [r[0] for r in rows]
        gene_ids = headers[1:]
        data = []
        for r in rows:
            data.append([_to_number(v) for v in r[1:]])
        frame = pd.DataFrame(data, index=sample_ids, columns=gene_ids).T
    frame.index = frame.index.astype(str)
    frame.columns = frame.columns.astype(str)
    if frame.index.duplicated().any():
        raise DatasetLoaderError("Duplicate gene identifiers in expression matrix", category="genes")
    return frame


def _to_number(value: str) -> float:
    try:
        # Prefer int when exact for raw-counts validation.
        if "." not in value and "e" not in value.lower():
            return float(int(value))
        return float(value)
    except ValueError as exc:
        raise DatasetLoaderError(
            f"Non-numeric expression value: {value!r}",
            category="parse",
        ) from exc


def _parse_metadata_rows(
    headers: list[str],
    rows: list[list[str]],
    *,
    sample_id_col: str,
    group_col: str,
    batch_col: str | None,
    evidence_col: str | None,
) -> dict[str, dict[str, str]]:
    header_index = {h: i for i, h in enumerate(headers)}
    if sample_id_col not in header_index:
        raise DatasetLoaderError(
            f"Metadata missing sample id column {sample_id_col!r}",
            category="sample_metadata",
        )
    if group_col not in header_index:
        raise DatasetLoaderError(
            f"Metadata missing group column {group_col!r}",
            category="sample_metadata",
        )
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        sid = row[header_index[sample_id_col]]
        entry: dict[str, str] = {"group": row[header_index[group_col]]}
        if batch_col and batch_col in header_index:
            entry["batch"] = row[header_index[batch_col]]
        if evidence_col and evidence_col in header_index:
            entry["evidence_kind"] = row[header_index[evidence_col]] or "observed"
        else:
            entry["evidence_kind"] = "observed"
        out[str(sid)] = entry
    return out
