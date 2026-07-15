"""Public API for scientific analysis modules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

import pandas as pd

from hss_scientific.bulk_rna.pipeline import run_bulk_rna_pipeline
from hss_scientific.bulk_rna.types import BulkRnaArtifacts, SampleRecord
from hss_scientific.pathway.analysis import run_ora, run_ranked_enrichment
from hss_scientific.pathway.provider import LocalFixturePathwayProvider
from hss_scientific.pathway.types import PathwayAnalysisResult, PathwayEnrichmentResult
from hss_scientific.prioritization.score import score_molecular_safety_priority
from hss_scientific.prioritization.types import EvidenceBundle, PrioritizationResult
from hss_scientific.recommendations.engine import recommend_experiments
from hss_scientific.recommendations.types import EvidenceContext, RecommendationResult
from hss_scientific.types import AnalysisDesign, EvidenceKind, ExpressionMatrixKind


class PackageInfo(TypedDict):
    name: str
    version: str


class NumericSummary(TypedDict):
    count: int
    mean: float
    minimum: float
    maximum: float


def package_info() -> PackageInfo:
    return {"name": "hss-scientific", "version": "0.1.0"}


def summarize_numeric_vector(values: Sequence[float]) -> NumericSummary:
    if not values:
        raise ValueError("values must be a non-empty sequence")
    total = 0.0
    minimum = values[0]
    maximum = values[0]
    for value in values:
        total += value
        if value < minimum:
            minimum = value
        if value > maximum:
            maximum = value
    count = len(values)
    return {
        "count": count,
        "mean": total / count,
        "minimum": minimum,
        "maximum": maximum,
    }


def analyze_bulk_rna(
    counts: pd.DataFrame,
    samples: Sequence[Mapping[str, str]],
    *,
    design: str = "observed_only",
    matrix_kind: str = "raw_counts",
) -> dict[str, Any]:
    sample_records = tuple(
        SampleRecord(
            sample_id=str(s["sample_id"]),
            group=str(s["group"]),
            evidence_kind=EvidenceKind(str(s.get("evidence_kind", "observed"))),
            batch=s.get("batch"),
        )
        for s in samples
    )
    artifacts = BulkRnaArtifacts(
        counts=counts,
        samples=sample_records,
        matrix_kind=ExpressionMatrixKind(matrix_kind),
    )
    result = run_bulk_rna_pipeline(artifacts, AnalysisDesign(design))
    if isinstance(result, dict):
        return {
            "method_name": "bulk_rna_differential_expression",
            "design": design,
            "results": {k: _bulk_result_dict(v) for k, v in result.items()},
        }
    return _bulk_result_dict(result)


def _bulk_result_dict(result: object) -> dict[str, Any]:
    from hss_scientific.bulk_rna.types import BulkRnaResult

    assert isinstance(result, BulkRnaResult)
    return {
        "method_name": "bulk_rna_differential_expression",
        "de_table": result.de_table.to_dict(orient="records"),
        "sample_qc": result.sample_qc.to_dict(orient="records"),
        "library_sizes": result.library_sizes.to_dict(orient="records"),
        "warnings": result.warnings,
        "limitations": result.limitations,
        "provenance": result.provenance,
        "config_version": result.config_version,
        "evidence_kinds_used": result.evidence_kinds_used,
    }


def analyze_pathways_ora(
    foreground: Sequence[str],
    universe: Sequence[str],
    *,
    filter_description: str | None = None,
) -> dict[str, Any]:
    provider = LocalFixturePathwayProvider()
    result = run_ora(foreground, universe, provider, filter_description=filter_description)
    return _pathway_result_dict(result)


def analyze_pathways_ranked(
    ranked_genes: Sequence[str],
    scores: Sequence[float],
    universe: Sequence[str],
) -> dict[str, Any]:
    provider = LocalFixturePathwayProvider()
    result = run_ranked_enrichment(ranked_genes, scores, universe, provider)
    return _pathway_result_dict(result)


def _pathway_result_dict(result: PathwayAnalysisResult) -> dict[str, Any]:
    return {
        "method": result.method,
        "config_version": result.config_version,
        "source_version": result.source_version,
        "universe": list(result.universe),
        "filter_description": result.filter_description,
        "results": [_pathway_item_dict(r) for r in result.results],
        "provenance": result.provenance,
        "limitations": result.limitations,
    }


def _pathway_item_dict(item: PathwayEnrichmentResult) -> dict[str, Any]:
    return {
        "pathway_id": item.pathway_id,
        "pathway_name": item.pathway_name,
        "method": item.method,
        "n_overlap": item.n_overlap,
        "raw_p_value": item.raw_p_value,
        "adjusted_p_value": item.adjusted_p_value,
        "enrichment_score": item.enrichment_score,
        "direction": item.direction,
        "evidence_classification": item.evidence_classification,
        "limitations": list(item.limitations),
        "warnings": list(item.warnings),
    }


def prioritize_molecular_safety(
    tissue_id: str,
    components: Mapping[str, float | None],
    evidence_kinds: Sequence[str],
    *,
    pathway_id: str | None = None,
    ood_status: str = "none",
    minimum_evidence_met: bool = True,
) -> dict[str, Any]:
    from hss_scientific.prioritization.types import OodStatus

    bundle = EvidenceBundle(
        tissue_id=tissue_id,
        pathway_id=pathway_id,
        evidence_kinds=tuple(evidence_kinds),
        components=dict(components),
        ood_status=OodStatus(ood_status),
        minimum_evidence_met=minimum_evidence_met,
    )
    result = score_molecular_safety_priority(bundle)
    return _prioritization_dict(result)


def _prioritization_dict(result: PrioritizationResult) -> dict[str, Any]:
    return {
        "score": result.score,
        "abstained": result.abstained,
        "abstention_reason": result.abstention_reason,
        "config_version": result.config_version,
        "weights_provisional": result.weights_provisional,
        "evidence_kinds": result.evidence_kinds,
        "ood_status": result.ood_status,
        "uncertainty_level": result.uncertainty_level,
        "interpretation": result.interpretation,
        "claim_boundary": (
            "This prioritization score is not a clinical toxicity probability "
            "and must not be interpreted as a safety verdict."
        ),
        "contributions": [
            {
                "name": c.name,
                "weight": c.weight,
                "value": c.value,
                "present": c.present,
                "contribution": c.contribution,
            }
            for c in result.contributions
        ],
        "provenance": result.provenance,
        "limitations": result.limitations,
    }


def recommend_next_experiments(
    context: Mapping[str, bool],
    *,
    constraints: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    from hss_scientific.recommendations.types import CostCategory, TimeCategory, UserConstraints

    evidence = EvidenceContext(
        dose_response_uncertain=bool(context.get("dose_response_uncertain", False)),
        temporal_ambiguity=bool(context.get("temporal_ambiguity", False)),
        transcriptomic_only=bool(context.get("transcriptomic_only", False)),
        suspected_off_target=bool(context.get("suspected_off_target", False)),
        generated_only_evidence=bool(context.get("generated_only_evidence", False)),
        conflicting_species_evidence=bool(context.get("conflicting_species_evidence", False)),
    )
    user_constraints: UserConstraints | None = None
    if constraints:
        user_constraints = UserConstraints(
            available_assay_types=(
                frozenset(constraints["available_assay_types"])
                if "available_assay_types" in constraints
                else None
            ),
            maximum_cost_category=(
                CostCategory(constraints["maximum_cost_category"])
                if "maximum_cost_category" in constraints
                else None
            ),
            maximum_time_category=(
                TimeCategory(constraints["maximum_time_category"])
                if "maximum_time_category" in constraints
                else None
            ),
        )
    result = recommend_experiments(evidence, user_constraints)
    return _recommendation_dict(result)


def _recommendation_dict(result: RecommendationResult) -> dict[str, Any]:
    return {
        "ranked": [
            {
                "recommendation_type": item.candidate.recommendation_type.value,
                "priority_score": item.priority_score,
                "rule_match": item.candidate.rule_match,
                "scientific_question": item.candidate.scientific_question,
                "rationale": item.candidate.rationale,
                "deprioritization_reasons": item.deprioritization_reasons,
            }
            for item in result.ranked
        ],
        "deprioritized": [
            {
                "recommendation_type": item.candidate.recommendation_type.value,
                "deprioritization_reasons": item.deprioritization_reasons,
            }
            for item in result.deprioritized
        ],
        "abstained": result.abstained,
        "abstention_reason": result.abstention_reason,
        "config_version": result.config_version,
        "limitations": result.limitations,
        "provenance": result.provenance,
    }
