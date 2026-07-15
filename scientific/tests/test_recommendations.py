"""Tests for experiment recommendation engine."""

from __future__ import annotations

from hss_scientific.recommendations import (
    CostCategory,
    EvidenceContext,
    FeasibilityCategory,
    RecommendationCandidate,
    RecommendationType,
    TimeCategory,
    UserConstraints,
    InfoGainCategory,
    recommend_experiments,
)


def _top_types(result: object) -> list[str]:
    from hss_scientific.recommendations.types import RecommendationResult

    assert isinstance(result, RecommendationResult)
    return [s.candidate.recommendation_type.value for s in result.ranked]


def test_dose_uncertainty_recommends_dose() -> None:
    result = recommend_experiments(EvidenceContext(dose_response_uncertain=True))
    assert not result.abstained
    assert RecommendationType.ADDITIONAL_DOSE.value in _top_types(result)
    top = result.ranked[0]
    assert top.candidate.rule_match


def test_temporal_ambiguity_recommends_time() -> None:
    result = recommend_experiments(EvidenceContext(temporal_ambiguity=True))
    assert RecommendationType.ADDITIONAL_TIME_POINT.value in _top_types(result)


def test_transcriptomic_only_recommends_orthogonal() -> None:
    result = recommend_experiments(EvidenceContext(transcriptomic_only=True))
    types = set(_top_types(result))
    assert RecommendationType.PROTEIN_LEVEL_VALIDATION.value in types or (
        RecommendationType.MITOCHONDRIAL_STRESS.value in types
    )


def test_off_target_recommends_panel() -> None:
    result = recommend_experiments(EvidenceContext(suspected_off_target=True))
    assert RecommendationType.OFF_TARGET_PANEL.value in _top_types(result)


def test_generated_only_recommends_observed_validation() -> None:
    result = recommend_experiments(EvidenceContext(generated_only_evidence=True))
    types = set(_top_types(result))
    assert (
        RecommendationType.MATCHED_TREATED_CONTROL_BULK_RNA.value in types
        or RecommendationType.PRIMARY_HUMAN_HEPATOCYTE.value in types
    )


def test_conflicting_species_recommends_cross_species() -> None:
    result = recommend_experiments(EvidenceContext(conflicting_species_evidence=True))
    assert RecommendationType.CROSS_SPECIES_COMPARISON.value in _top_types(result)


def test_constraints_honored() -> None:
    allowed = frozenset({"proteomics", "target_engagement", "mechanistic", "mito_stress"})
    result = recommend_experiments(
        EvidenceContext(transcriptomic_only=True),
        UserConstraints(
            available_assay_types=allowed,
            maximum_cost_category=CostCategory.MODERATE,
            maximum_time_category=TimeCategory.MEDIUM,
        ),
    )
    assert not result.abstained
    for item in result.ranked:
        assert _cost_ok(item.candidate.cost_category, CostCategory.MODERATE)
        assert _time_ok(item.candidate.time_category, TimeCategory.MEDIUM)
        if item.candidate.required_assay_type:
            assert item.candidate.required_assay_type in allowed
    # High-cost / unavailable assays should appear in deprioritized with reasons
    assert result.deprioritized
    assert any(s.deprioritization_reasons for s in result.deprioritized)


def _cost_ok(cost: CostCategory, maximum: CostCategory) -> bool:
    order = {CostCategory.LOW: 1, CostCategory.MODERATE: 2, CostCategory.HIGH: 3}
    return order[cost] <= order[maximum]


def _time_ok(time: CostCategory, maximum: TimeCategory) -> bool:
    order = {TimeCategory.SHORT: 1, TimeCategory.MEDIUM: 2, TimeCategory.LONG: 3}
    return order[time] <= order[maximum]


def test_abstention_when_none_feasible() -> None:
    only = [
        RecommendationCandidate(
            recommendation_type=RecommendationType.CROSS_SPECIES_COMPARISON,
            scientific_question="q",
            uncertainty_addressed="u",
            rationale="r",
            supporting_evidence_ids=(),
            assumptions=(),
            expected_information_gain=InfoGainCategory.HIGH,
            cost_category=CostCategory.HIGH,
            time_category=TimeCategory.LONG,
            feasibility_category=FeasibilityCategory.INFEASIBLE,
            contraindications=(),
            limitations=(),
            required_assay_type="cross_species",
            rule_match=True,
        )
    ]
    result = recommend_experiments(
        EvidenceContext(),
        UserConstraints(available_assay_types=frozenset({"other"})),
        candidates=only,
    )
    assert result.abstained
    assert result.abstention_reason


def test_deprioritization_reasons_present() -> None:
    result = recommend_experiments(
        EvidenceContext(dose_response_uncertain=True, transcriptomic_only=True)
    )
    assert len(result.ranked) >= 2
    assert any(s.deprioritization_reasons for s in result.ranked[1:])
    assert result.config_version == "exp-rec-v1"
    assert any("Bayesian" in lim or "heuristic" in lim.lower() for lim in result.limitations)
