"""Experiment recommendation types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class InfoGainCategory(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    DECISIVE = "decisive"


class CostCategory(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class TimeCategory(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class FeasibilityCategory(StrEnum):
    INFEASIBLE = "infeasible"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class RecommendationType(StrEnum):
    ADDITIONAL_DOSE = "additional_dose"
    ADDITIONAL_TIME_POINT = "additional_time_point"
    PROTEIN_LEVEL_VALIDATION = "protein_level_validation"
    MITOCHONDRIAL_STRESS = "mitochondrial_stress"
    OFF_TARGET_PANEL = "off_target_panel"
    MATCHED_TREATED_CONTROL_BULK_RNA = "matched_treated_control_bulk_rna"
    PRIMARY_HUMAN_HEPATOCYTE = "primary_human_hepatocyte"
    CROSS_SPECIES_COMPARISON = "cross_species_comparison"


_INFO_MAP = {
    InfoGainCategory.LOW: 1,
    InfoGainCategory.MODERATE: 2,
    InfoGainCategory.HIGH: 3,
    InfoGainCategory.DECISIVE: 4,
}
_COST_MAP = {CostCategory.LOW: 1, CostCategory.MODERATE: 2, CostCategory.HIGH: 3}
_TIME_MAP = {TimeCategory.SHORT: 1, TimeCategory.MEDIUM: 2, TimeCategory.LONG: 3}
_FEASIBILITY_MAP = {
    FeasibilityCategory.INFEASIBLE: 0,
    FeasibilityCategory.LOW: 1,
    FeasibilityCategory.MODERATE: 2,
    FeasibilityCategory.HIGH: 3,
}


@dataclass(frozen=True, slots=True)
class EvidenceContext:
    dose_response_uncertain: bool = False
    temporal_ambiguity: bool = False
    transcriptomic_only: bool = False
    suspected_off_target: bool = False
    generated_only_evidence: bool = False
    conflicting_species_evidence: bool = False


@dataclass(frozen=True, slots=True)
class UserConstraints:
    available_assay_types: frozenset[str] | None = None
    maximum_cost_category: CostCategory | None = None
    maximum_time_category: TimeCategory | None = None


@dataclass(frozen=True, slots=True)
class RecommendationCandidate:
    recommendation_type: RecommendationType
    scientific_question: str
    uncertainty_addressed: str
    rationale: str
    supporting_evidence_ids: tuple[str, ...]
    assumptions: tuple[str, ...]
    expected_information_gain: InfoGainCategory
    cost_category: CostCategory
    time_category: TimeCategory
    feasibility_category: FeasibilityCategory
    contraindications: tuple[str, ...]
    limitations: tuple[str, ...]
    required_assay_type: str | None = None
    rule_match: bool = False


@dataclass
class RankedRecommendation:
    candidate: RecommendationCandidate
    priority_score: float
    deprioritization_reasons: list[str] = field(default_factory=list)


@dataclass
class RecommendationResult:
    ranked: list[RankedRecommendation]
    deprioritized: list[RankedRecommendation]
    abstained: bool
    abstention_reason: str | None
    config_version: str
    limitations: list[str]
    provenance: dict[str, Any] = field(default_factory=dict)
