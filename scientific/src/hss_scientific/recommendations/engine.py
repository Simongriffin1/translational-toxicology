"""Rule-based experiment recommendation engine (exp-rec-v1)."""

from __future__ import annotations

from hss_scientific.provenance import ProvenanceRecord, sha256_text, utc_now_iso
from hss_scientific.recommendations.types import (
    CostCategory,
    EvidenceContext,
    FeasibilityCategory,
    InfoGainCategory,
    RankedRecommendation,
    RecommendationCandidate,
    RecommendationResult,
    RecommendationType,
    TimeCategory,
    UserConstraints,
    _COST_MAP,
    _FEASIBILITY_MAP,
    _INFO_MAP,
    _TIME_MAP,
)

_CONFIG_VERSION = "exp-rec-v1"


def recommend_experiments(
    context: EvidenceContext,
    constraints: UserConstraints | None = None,
    *,
    candidates: list[RecommendationCandidate] | None = None,
) -> RecommendationResult:
    cons = constraints or UserConstraints()
    pool = candidates if candidates is not None else _default_candidates(context)

    ranked: list[RankedRecommendation] = []
    deprioritized: list[RankedRecommendation] = []

    for candidate in pool:
        feasible, reasons = _check_constraints(candidate, cons)
        score = _eiv_score(candidate)
        item = RankedRecommendation(
            candidate=candidate,
            priority_score=score,
            deprioritization_reasons=reasons,
        )
        if feasible:
            ranked.append(item)
        else:
            deprioritized.append(item)

    if not ranked:
        return RecommendationResult(
            ranked=[],
            deprioritized=deprioritized,
            abstained=True,
            abstention_reason="no feasible recommendations under current constraints",
            config_version=_CONFIG_VERSION,
            limitations=_limitations(),
            provenance=_provenance(context),
        )

    ranked.sort(key=_sort_key, reverse=True)

    for idx, item in enumerate(ranked):
        if idx > 0 and not item.deprioritization_reasons:
            item.deprioritization_reasons = [
                f"lower priority than {ranked[0].candidate.recommendation_type.value}"
            ]

    return RecommendationResult(
        ranked=ranked,
        deprioritized=deprioritized,
        abstained=False,
        abstention_reason=None,
        config_version=_CONFIG_VERSION,
        limitations=_limitations(),
        provenance=_provenance(context),
    )


def _default_candidates(context: EvidenceContext) -> list[RecommendationCandidate]:
    candidates: list[RecommendationCandidate] = []

    if context.dose_response_uncertain:
        candidates.append(
            _candidate(
                RecommendationType.ADDITIONAL_DOSE,
                "What is the dose-response relationship?",
                "dose-response curve uncertainty",
                "Additional doses clarify exposure-response.",
                InfoGainCategory.HIGH,
                CostCategory.MODERATE,
                TimeCategory.MEDIUM,
                FeasibilityCategory.HIGH,
                required_assay_type="dose_response",
                rule_match=True,
            )
        )

    if context.temporal_ambiguity:
        candidates.append(
            _candidate(
                RecommendationType.ADDITIONAL_TIME_POINT,
                "When do transcriptomic changes emerge?",
                "temporal dynamics",
                "Additional time points resolve temporal ambiguity.",
                InfoGainCategory.MODERATE,
                CostCategory.MODERATE,
                TimeCategory.MEDIUM,
                FeasibilityCategory.HIGH,
                required_assay_type="transcriptomics",
                rule_match=True,
            )
        )

    if context.transcriptomic_only:
        candidates.extend(
            [
                _candidate(
                    RecommendationType.PROTEIN_LEVEL_VALIDATION,
                    "Do transcriptomic changes translate to protein?",
                    "orthogonal validation",
                    "Proteomics validates transcriptomic signals.",
                    InfoGainCategory.HIGH,
                    CostCategory.HIGH,
                    TimeCategory.LONG,
                    FeasibilityCategory.MODERATE,
                    required_assay_type="proteomics",
                ),
                _candidate(
                    RecommendationType.MITOCHONDRIAL_STRESS,
                    "Is mitochondrial stress present?",
                    "mechanistic orthogonal readout",
                    "Mitochondrial stress assay adds non-transcriptomic evidence.",
                    InfoGainCategory.MODERATE,
                    CostCategory.MODERATE,
                    TimeCategory.MEDIUM,
                    FeasibilityCategory.HIGH,
                    required_assay_type="mito_stress",
                ),
            ]
        )

    if context.suspected_off_target:
        candidates.append(
            _candidate(
                RecommendationType.OFF_TARGET_PANEL,
                "Are off-target effects contributing?",
                "off-target liability",
                "Target panel clarifies selectivity concerns.",
                InfoGainCategory.HIGH,
                CostCategory.MODERATE,
                TimeCategory.MEDIUM,
                FeasibilityCategory.HIGH,
                required_assay_type="target_engagement",
                rule_match=True,
            )
        )

    if context.generated_only_evidence:
        candidates.extend(
            [
                _candidate(
                    RecommendationType.MATCHED_TREATED_CONTROL_BULK_RNA,
                    "Can generated signals be validated in observed RNA-seq?",
                    "observed validation",
                    "Matched bulk RNA-seq validates generated profiles.",
                    InfoGainCategory.DECISIVE,
                    CostCategory.HIGH,
                    TimeCategory.LONG,
                    FeasibilityCategory.MODERATE,
                    required_assay_type="transcriptomics",
                    rule_match=True,
                ),
                _candidate(
                    RecommendationType.PRIMARY_HUMAN_HEPATOCYTE,
                    "Do effects replicate in primary human hepatocytes?",
                    "human-relevant observed system",
                    "Primary hepatocytes provide observed human-relevant data.",
                    InfoGainCategory.HIGH,
                    CostCategory.HIGH,
                    TimeCategory.LONG,
                    FeasibilityCategory.MODERATE,
                    required_assay_type="primary_hepatocyte",
                    rule_match=True,
                ),
            ]
        )

    if context.conflicting_species_evidence:
        candidates.append(
            _candidate(
                RecommendationType.CROSS_SPECIES_COMPARISON,
                "Do species disagree on the molecular response?",
                "species concordance",
                "Cross-species comparison resolves conflicting evidence.",
                InfoGainCategory.HIGH,
                CostCategory.HIGH,
                TimeCategory.LONG,
                FeasibilityCategory.MODERATE,
                required_assay_type="cross_species",
                rule_match=True,
            )
        )

    if not candidates:
        candidates.append(
            _candidate(
                RecommendationType.PROTEIN_LEVEL_VALIDATION,
                "What orthogonal evidence supports the transcriptomic signal?",
                "general uncertainty reduction",
                "Default orthogonal validation when no specific gap flagged.",
                InfoGainCategory.LOW,
                CostCategory.MODERATE,
                TimeCategory.MEDIUM,
                FeasibilityCategory.MODERATE,
                required_assay_type="proteomics",
            )
        )

    return candidates


def _candidate(
    rec_type: RecommendationType,
    question: str,
    uncertainty: str,
    rationale: str,
    info: InfoGainCategory,
    cost: CostCategory,
    time: TimeCategory,
    feasibility: FeasibilityCategory,
    *,
    required_assay_type: str | None = None,
    rule_match: bool = False,
) -> RecommendationCandidate:
    return RecommendationCandidate(
        recommendation_type=rec_type,
        scientific_question=question,
        uncertainty_addressed=uncertainty,
        rationale=rationale,
        supporting_evidence_ids=(),
        assumptions=(),
        expected_information_gain=info,
        cost_category=cost,
        time_category=time,
        feasibility_category=feasibility,
        contraindications=(),
        limitations=("Heuristic ranking only; not calibrated utility.",),
        required_assay_type=required_assay_type,
        rule_match=rule_match,
    )


def _eiv_score(candidate: RecommendationCandidate) -> float:
    i_val = _INFO_MAP[candidate.expected_information_gain]
    f_val = _FEASIBILITY_MAP[candidate.feasibility_category]
    c_val = _COST_MAP[candidate.cost_category]
    t_val = _TIME_MAP[candidate.time_category]
    boost = 1.0 + (0.25 if candidate.rule_match else 0.0)
    if f_val == 0 or c_val == 0 or t_val == 0:
        return 0.0
    return i_val * f_val * (1.0 / c_val) * (1.0 / t_val) * boost


def _check_constraints(
    candidate: RecommendationCandidate,
    constraints: UserConstraints,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if candidate.feasibility_category == FeasibilityCategory.INFEASIBLE:
        reasons.append("feasibility is infeasible")
        return False, reasons

    if constraints.maximum_cost_category is not None:
        if _COST_MAP[candidate.cost_category] > _COST_MAP[constraints.maximum_cost_category]:
            reasons.append(
                f"cost {candidate.cost_category.value} exceeds maximum "
                f"{constraints.maximum_cost_category.value}"
            )
            return False, reasons

    if constraints.maximum_time_category is not None:
        if _TIME_MAP[candidate.time_category] > _TIME_MAP[constraints.maximum_time_category]:
            reasons.append(
                f"time {candidate.time_category.value} exceeds maximum "
                f"{constraints.maximum_time_category.value}"
            )
            return False, reasons

    if constraints.available_assay_types is not None and candidate.required_assay_type:
        if candidate.required_assay_type not in constraints.available_assay_types:
            reasons.append(
                f"required assay {candidate.required_assay_type} not in available assays"
            )
            return False, reasons

    return True, reasons


def _sort_key(item: RankedRecommendation) -> tuple[float, int, int, int, str]:
    c = item.candidate
    return (
        item.priority_score,
        _INFO_MAP[c.expected_information_gain],
        _FEASIBILITY_MAP[c.feasibility_category],
        -_COST_MAP[c.cost_category],
        c.recommendation_type.value,
    )


def _limitations() -> list[str]:
    return [
        "Expected information value is a transparent heuristic, not Bayesian EVPI.",
        "Cost and time categories are comparative placeholders, not quotes.",
        "Recommendations do not claim clinical benefit of running an experiment.",
    ]


def _provenance(context: EvidenceContext) -> dict[str, object]:
    flags = ",".join(
        k
        for k, v in (
            ("dose", context.dose_response_uncertain),
            ("temporal", context.temporal_ambiguity),
            ("transcriptomic_only", context.transcriptomic_only),
            ("off_target", context.suspected_off_target),
            ("generated_only", context.generated_only_evidence),
            ("species", context.conflicting_species_evidence),
        )
        if v
    )
    return ProvenanceRecord(
        method_name="experiment_recommendation",
        method_version=_CONFIG_VERSION,
        config_version=_CONFIG_VERSION,
        input_hashes=(sha256_text(flags or "default"),),
        processing_steps=("rule_match", "constraint_filter", "eiv_rank"),
        timestamp_utc=utc_now_iso(),
    ).to_dict()
