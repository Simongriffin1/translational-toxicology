"""Deterministic synthetic bulk RNA fixtures (small)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from hss_scientific.bulk_rna.types import BulkRnaArtifacts, SampleRecord
from hss_scientific.types import EvidenceKind, ExpressionMatrixKind


def _base_counts(
    n_genes: int,
    sample_ids: list[str],
    rng: np.random.Generator,
    *,
    treated: set[str] | None = None,
    effect_genes: list[str] | None = None,
    effect_size: float = 0.0,
    batch_shift: dict[str, float] | None = None,
    gene_prefix: str = "G",
) -> pd.DataFrame:
    genes = [f"{gene_prefix}{i}" for i in range(n_genes)]
    mat = rng.poisson(lam=100.0, size=(n_genes, len(sample_ids))).astype(float)
    treated = treated or set()
    effect_genes = effect_genes or []
    batch_shift = batch_shift or {}
    for j, sid in enumerate(sample_ids):
        if sid in treated:
            for gname in effect_genes:
                i = genes.index(gname)
                mat[i, j] = rng.poisson(lam=100.0 * (2.0**effect_size))
        if sid in batch_shift:
            mat[:, j] = mat[:, j] * batch_shift[sid]
    return pd.DataFrame(mat, index=genes, columns=sample_ids)


def make_samples(
    ids_groups: list[tuple[str, str]],
    kind: EvidenceKind = EvidenceKind.OBSERVED,
    batches: dict[str, str] | None = None,
) -> tuple[SampleRecord, ...]:
    batches = batches or {}
    return tuple(
        SampleRecord(
            sample_id=sid,
            group=group,
            evidence_kind=kind,
            batch=batches.get(sid),
        )
        for sid, group in ids_groups
    )


def fixture_strong_effect(seed: int = 0) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    ids = ["c1", "c2", "c3", "t1", "t2", "t3"]
    counts = _base_counts(
        40,
        ids,
        rng,
        treated={"t1", "t2", "t3"},
        effect_genes=["G0", "G1", "G2", "G3", "G4"],
        effect_size=2.0,
    )
    return BulkRnaArtifacts(
        counts=counts,
        samples=make_samples([(i, "control" if i.startswith("c") else "treated") for i in ids]),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_true_null(seed: int = 1) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    ids = ["c1", "c2", "c3", "t1", "t2", "t3"]
    counts = _base_counts(50, ids, rng, treated=set(), effect_genes=[], effect_size=0.0)
    return BulkRnaArtifacts(
        counts=counts,
        samples=make_samples([(i, "control" if i.startswith("c") else "treated") for i in ids]),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_batch_only(seed: int = 2) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    ids = ["c1", "c2", "c3", "t1", "t2", "t3"]
    # Control in batch A, treated in batch B — confound
    counts = _base_counts(
        40,
        ids,
        rng,
        batch_shift={"c1": 1.0, "c2": 1.0, "c3": 1.0, "t1": 3.0, "t2": 3.0, "t3": 3.0},
    )
    batches = {i: ("A" if i.startswith("c") else "B") for i in ids}
    return BulkRnaArtifacts(
        counts=counts,
        samples=make_samples(
            [(i, "control" if i.startswith("c") else "treated") for i in ids],
            batches=batches,
        ),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_unbalanced(seed: int = 3) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    ids = ["c1", "c2", "t1", "t2", "t3", "t4", "t5"]
    counts = _base_counts(
        30,
        ids,
        rng,
        treated={"t1", "t2", "t3", "t4", "t5"},
        effect_genes=["G0", "G1"],
        effect_size=1.5,
    )
    return BulkRnaArtifacts(
        counts=counts,
        samples=make_samples([(i, "control" if i.startswith("c") else "treated") for i in ids]),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_low_n(seed: int = 4) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    ids = ["c1", "c2", "t1", "t2"]
    counts = _base_counts(
        25,
        ids,
        rng,
        treated={"t1", "t2"},
        effect_genes=["G0"],
        effect_size=2.0,
    )
    return BulkRnaArtifacts(
        counts=counts,
        samples=make_samples([(i, "control" if i.startswith("c") else "treated") for i in ids]),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_duplicates(seed: int = 5) -> BulkRnaArtifacts:
    art = fixture_strong_effect(seed)
    # Exact duplicate of c1 as c1dup
    counts = art.counts.copy()
    counts["c1dup"] = counts["c1"]
    samples = art.samples + (SampleRecord("c1dup", "control", EvidenceKind.OBSERVED),)
    return BulkRnaArtifacts(
        counts=counts,
        samples=samples,
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_outlier(seed: int = 6) -> BulkRnaArtifacts:
    art = fixture_strong_effect(seed)
    counts = art.counts.copy()
    counts["t3"] = counts["t3"] * 50.0
    # keep integer-like
    counts = counts.round()
    return BulkRnaArtifacts(
        counts=counts,
        samples=art.samples,
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )


def fixture_generated_vs_observed(seed: int = 7) -> BulkRnaArtifacts:
    rng = np.random.default_rng(seed)
    obs_ids = ["oc1", "oc2", "oc3", "ot1", "ot2", "ot3"]
    gen_ids = ["gc1", "gc2", "gc3", "gt1", "gt2", "gt3"]
    obs = _base_counts(
        30,
        obs_ids,
        rng,
        treated={"ot1", "ot2", "ot3"},
        effect_genes=["G0", "G1", "G2"],
        effect_size=2.0,
    )
    gen = _base_counts(
        30,
        gen_ids,
        rng,
        treated={"gt1", "gt2", "gt3"},
        effect_genes=["G0", "G1", "G2"],
        effect_size=1.0,
    )
    gen.index = obs.index
    counts = pd.concat([obs, gen], axis=1)
    samples = tuple(
        SampleRecord(
            sample_id=sid,
            group="control" if sid[1] == "c" else "treated",
            evidence_kind=EvidenceKind.OBSERVED if sid.startswith("o") else EvidenceKind.GENERATED,
        )
        for sid in obs_ids + gen_ids
    )
    return BulkRnaArtifacts(
        counts=counts,
        samples=samples,
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )
