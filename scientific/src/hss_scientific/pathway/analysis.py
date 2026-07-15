"""Pathway over-representation and ranked-list enrichment."""

from __future__ import annotations

from typing import Sequence

import numpy as np
from scipy import stats

from hss_scientific.pathway.provider import PathwayProvider
from hss_scientific.pathway.types import (
    EffectDirection,
    PathwayAnalysisResult,
    PathwayEnrichmentResult,
    PathwayGeneSet,
    PathwayMethod,
)
from hss_scientific.provenance import ProvenanceRecord, sha256_text, utc_now_iso
from hss_scientific.stats_utils import benjamini_hochberg

_ORA_VERSION = "pathway-ora-v1"
_RANK_VERSION = "pathway-rank-v1"
_MIN_PATHWAY_SIZE = 5
_MAX_PATHWAY_SIZE = 500


def run_ora(
    foreground: Sequence[str],
    universe: Sequence[str],
    provider: PathwayProvider,
    *,
    filter_description: str | None = None,
) -> PathwayAnalysisResult:
    fg_set = set(foreground)
    uni_set = set(universe)
    _validate_foreground_subset(fg_set, uni_set)

    collection = provider.get_collection()
    raw_results: list[PathwayEnrichmentResult] = []
    for pathway in collection.pathways:
        raw_results.append(_ora_single(pathway, fg_set, uni_set, filter_description))

    return _finalize_results(
        raw_results,
        method=PathwayMethod.ORA.value,
        config_version=_ORA_VERSION,
        source_version=collection.source_version,
        universe=tuple(sorted(uni_set)),
        filter_description=filter_description,
        foreground=fg_set,
    )


def run_ranked_enrichment(
    ranked_genes: Sequence[str],
    scores: Sequence[float],
    universe: Sequence[str],
    provider: PathwayProvider,
) -> PathwayAnalysisResult:
    if set(ranked_genes) != set(universe):
        raise ValueError("ranked gene list must contain exactly the gene universe")
    if len(ranked_genes) != len(scores):
        raise ValueError("ranked genes and scores must have the same length")

    score_map = {g: float(s) for g, s in zip(ranked_genes, scores, strict=True)}
    uni_set = set(universe)
    collection = provider.get_collection()
    raw_results: list[PathwayEnrichmentResult] = []
    for pathway in collection.pathways:
        raw_results.append(_ranked_single(pathway, score_map, uni_set))

    return _finalize_results(
        raw_results,
        method=PathwayMethod.RANKED.value,
        config_version=_RANK_VERSION,
        source_version=collection.source_version,
        universe=tuple(sorted(uni_set)),
        filter_description=None,
        foreground=set(ranked_genes),
    )


def _validate_foreground_subset(foreground: set[str], universe: set[str]) -> None:
    extra = foreground - universe
    if extra:
        raise ValueError(f"foreground genes must be a subset of universe; unknown: {sorted(extra)}")


def _ora_single(
    pathway: PathwayGeneSet,
    foreground: set[str],
    universe: set[str],
    filter_description: str | None,
) -> PathwayEnrichmentResult:
    pathway_in_uni = pathway.genes & universe
    overlap = pathway.genes & foreground
    a = len(overlap)
    b = len(foreground) - a
    c = len(pathway_in_uni) - a
    d = len(universe) - len(foreground) - c
    table = [[a, b], [c, d]]
    _, p_value = stats.fisher_exact(table, alternative="greater")
    odds_ratio = (a * d) / (b * c) if b > 0 and c > 0 else float("inf") if a > 0 else 0.0

    limitations: list[str] = [
        "ORA enrichment is hypothesis support, not proof of toxicity.",
        f"Direction is {EffectDirection.NOT_APPLICABLE.value} for ORA by construction.",
    ]
    if filter_description:
        limitations.append(f"Foreground filter applied: {filter_description}")

    warnings = _pathway_size_warnings(len(pathway_in_uni))

    return PathwayEnrichmentResult(
        pathway_id=pathway.pathway_id,
        pathway_name=pathway.pathway_name,
        method=PathwayMethod.ORA.value,
        n_overlap=a,
        n_foreground=len(foreground),
        n_pathway_in_universe=len(pathway_in_uni),
        n_universe=len(universe),
        raw_p_value=float(p_value),
        adjusted_p_value=float(p_value),
        enrichment_score=float(odds_ratio) if np.isfinite(odds_ratio) else 0.0,
        direction=EffectDirection.NOT_APPLICABLE.value,
        evidence_classification="pathway_enrichment_not_toxicity_proof",
        limitations=tuple(limitations),
        warnings=tuple(warnings),
    )


def _ranked_single(
    pathway: PathwayGeneSet,
    scores: dict[str, float],
    universe: set[str],
) -> PathwayEnrichmentResult:
    pathway_in_uni = pathway.genes & universe
    member_scores = [scores[g] for g in universe if g in pathway_in_uni]
    background_scores = [scores[g] for g in universe if g not in pathway_in_uni]
    if not member_scores or not background_scores:
        p_value = 1.0
        rank_biserial = 0.0
        direction = EffectDirection.NOT_APPLICABLE.value
    else:
        u_stat, p_value = stats.mannwhitneyu(
            member_scores, background_scores, alternative="two-sided"
        )
        n1 = len(member_scores)
        n2 = len(background_scores)
        rank_biserial = 1.0 - (2.0 * float(u_stat)) / (n1 * n2)
        mean_member = float(np.mean(member_scores))
        mean_bg = float(np.mean(background_scores))
        if mean_member > mean_bg:
            direction = EffectDirection.UP.value
        elif mean_member < mean_bg:
            direction = EffectDirection.DOWN.value
        else:
            direction = EffectDirection.NOT_APPLICABLE.value

    warnings = _pathway_size_warnings(len(pathway_in_uni))
    return PathwayEnrichmentResult(
        pathway_id=pathway.pathway_id,
        pathway_name=pathway.pathway_name,
        method=PathwayMethod.RANKED.value,
        n_overlap=len(pathway_in_uni & set(scores)),
        n_foreground=len(universe),
        n_pathway_in_universe=len(pathway_in_uni),
        n_universe=len(universe),
        raw_p_value=float(p_value),
        adjusted_p_value=float(p_value),
        enrichment_score=float(rank_biserial),
        direction=direction,
        evidence_classification="pathway_enrichment_not_toxicity_proof",
        limitations=("Ranked enrichment is hypothesis support, not proof of toxicity.",),
        warnings=tuple(warnings),
    )


def _pathway_size_warnings(pathway_size: int) -> list[str]:
    warnings: list[str] = []
    if pathway_size < _MIN_PATHWAY_SIZE:
        warnings.append(
            f"pathway size {pathway_size} is below configured minimum {_MIN_PATHWAY_SIZE}"
        )
    if pathway_size > _MAX_PATHWAY_SIZE:
        warnings.append(
            f"pathway size {pathway_size} exceeds configured maximum {_MAX_PATHWAY_SIZE}"
        )
    return warnings


def _finalize_results(
    raw_results: list[PathwayEnrichmentResult],
    *,
    method: str,
    config_version: str,
    source_version: str,
    universe: tuple[str, ...],
    filter_description: str | None,
    foreground: set[str],
) -> PathwayAnalysisResult:
    p_values = np.array([r.raw_p_value for r in raw_results], dtype=float)
    adjusted = benjamini_hochberg(p_values)
    finalized: list[PathwayEnrichmentResult] = []
    for raw, adj in zip(raw_results, adjusted, strict=True):
        finalized.append(
            PathwayEnrichmentResult(
                pathway_id=raw.pathway_id,
                pathway_name=raw.pathway_name,
                method=raw.method,
                n_overlap=raw.n_overlap,
                n_foreground=raw.n_foreground,
                n_pathway_in_universe=raw.n_pathway_in_universe,
                n_universe=raw.n_universe,
                raw_p_value=raw.raw_p_value,
                adjusted_p_value=float(adj),
                enrichment_score=raw.enrichment_score,
                direction=raw.direction,
                evidence_classification=raw.evidence_classification,
                limitations=raw.limitations,
                warnings=raw.warnings,
            )
        )
    finalized.sort(key=lambda r: (r.adjusted_p_value, r.pathway_id))

    provenance = ProvenanceRecord(
        method_name=f"pathway_{method}",
        method_version=config_version,
        config_version=config_version,
        input_hashes=(sha256_text("|".join(sorted(foreground)) + "|" + "|".join(universe)),),
        processing_steps=(method, "benjamini_hochberg", "provenance_recording"),
        timestamp_utc=utc_now_iso(),
    ).to_dict()

    return PathwayAnalysisResult(
        method=method,
        config_version=config_version,
        source_version=source_version,
        universe=universe,
        filter_description=filter_description,
        results=finalized,
        provenance=provenance,
        limitations=[
            "Pathway enrichment is hypothesis support, not proof of toxicity.",
            "Gene universe is recorded for every test.",
        ],
    )
