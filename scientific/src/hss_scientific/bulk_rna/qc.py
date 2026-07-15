"""QC helpers for bulk RNA-seq pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd

from hss_scientific.bulk_rna.types import BulkRnaArtifacts, BulkRnaConfig, SampleRecord


def validate_raw_counts_integer(counts: pd.DataFrame) -> None:
    """Fail closed when raw counts contain non-integer values."""
    arr = counts.to_numpy(dtype=float)
    if not np.allclose(arr, np.round(arr)):
        raise ValueError("raw_counts matrix contains non-integer values")


def compute_library_sizes(counts: pd.DataFrame) -> pd.Series:
    return counts.sum(axis=0)


def robust_z_scores(values: pd.Series) -> pd.Series:
    median = float(values.median())
    mad = float((values - median).abs().median())
    if mad == 0.0:
        return pd.Series(0.0, index=values.index)
    return (values - median) / (1.4826 * mad)


def detect_outliers(
    library_sizes: pd.Series,
    threshold: float,
) -> list[str]:
    z = robust_z_scores(library_sizes)
    return [str(sid) for sid, zval in z.items() if abs(float(zval)) > threshold]


def detect_duplicates(counts: pd.DataFrame) -> list[str]:
    """Return sample IDs that are exact duplicates of an earlier column."""
    duplicate_ids: list[str] = []
    seen: list[tuple[str, tuple[float, ...]]] = []
    for col in counts.columns:
        signature = tuple(counts[col].to_numpy(dtype=float).tolist())
        for prior_id, prior_sig in seen:
            if signature == prior_sig:
                duplicate_ids.append(str(col))
                break
        else:
            seen.append((str(col), signature))
    return duplicate_ids


def detect_batch_confound(samples: tuple[SampleRecord, ...]) -> bool:
    batches = {s.batch for s in samples if s.batch is not None}
    if not batches:
        return False
    for batch in batches:
        groups_in_batch = {s.group for s in samples if s.batch == batch}
        all_groups = {s.group for s in samples}
        if (
            groups_in_batch
            and groups_in_batch != all_groups
            and len(groups_in_batch) < len(all_groups)
        ):
            return True
    return False


def group_counts(samples: tuple[SampleRecord, ...], group: str) -> int:
    return sum(1 for s in samples if s.group == group)


def build_sample_qc(
    artifacts: BulkRnaArtifacts,
    library_sizes: pd.Series,
    outlier_ids: list[str],
    duplicate_ids: list[str],
    removed: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    z = robust_z_scores(library_sizes)
    for sample in artifacts.samples:
        sid = sample.sample_id
        if sid in removed:
            continue
        rows.append(
            {
                "sample_id": sid,
                "group": sample.group,
                "evidence_kind": sample.evidence_kind.value,
                "batch": sample.batch,
                "library_size": float(library_sizes[sid]),
                "library_size_z": float(z[sid]),
                "is_outlier": sid in outlier_ids,
                "is_duplicate": sid in duplicate_ids,
            }
        )
    return pd.DataFrame(rows)


def collect_qc_warnings(
    artifacts: BulkRnaArtifacts,
    cfg: BulkRnaConfig,
    outlier_ids: list[str],
    duplicate_ids: list[str],
) -> list[str]:
    warnings: list[str] = []
    n_control = group_counts(artifacts.samples, cfg.control_group)
    n_treated = group_counts(artifacts.samples, cfg.treated_group)
    if n_control == 0 or n_treated == 0:
        warnings.append("missing comparator group for differential expression")
    if abs(n_control - n_treated) >= 2:
        warnings.append("unbalanced group sizes may inflate variance uncertainty")
    if len(artifacts.samples) <= 4:
        warnings.append("low sample size limits statistical power")
    if duplicate_ids:
        warnings.append(f"duplicate sample profiles detected: {', '.join(sorted(duplicate_ids))}")
    if outlier_ids:
        warnings.append(
            f"library-size outlier samples flagged (not removed): {', '.join(sorted(outlier_ids))}"
        )
    if detect_batch_confound(artifacts.samples):
        warnings.append(
            "batch structure detected that may confound group comparison; "
            "not automatically corrected in this phase"
        )
    return warnings


def apply_sample_removal(
    artifacts: BulkRnaArtifacts,
    remove_ids: tuple[str, ...],
) -> tuple[BulkRnaArtifacts, list[str]]:
    if not remove_ids:
        return artifacts, []
    remove_set = set(remove_ids)
    kept_samples = tuple(s for s in artifacts.samples if s.sample_id not in remove_set)
    kept_cols = [s.sample_id for s in kept_samples]
    counts = artifacts.counts.loc[:, kept_cols]
    removed = [sid for sid in remove_ids if sid in artifacts.counts.columns]
    return (
        BulkRnaArtifacts(counts=counts, samples=kept_samples, matrix_kind=artifacts.matrix_kind),
        removed,
    )
