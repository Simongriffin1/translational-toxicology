"""Molecular safety-prioritization types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class OodStatus(StrEnum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


BANNED_SAFE_LANGUAGE: tuple[str, ...] = (
    "the drug is safe",
    "the compound is safe",
    "clinically safe",
    "toxicity probability",
    "probability the drug is unsafe",
    "safety verdict",
    "validated toxicity prediction",
)

POSITIVE_COMPONENTS: tuple[str, ...] = (
    "perturbation_magnitude",
    "replicate_consistency",
    "method_consistency",
    "stress_pathway_evidence",
    "tissue_relevance",
    "target_expression",
    "known_mechanism",
    "observed_data_agreement",
    "external_evidence",
)

PENALTY_COMPONENTS: tuple[str, ...] = (
    "uncertainty_penalty",
    "ood_penalty",
    "generated_only_penalty",
    "conflicting_evidence_penalty",
)

DEFAULT_WEIGHTS: dict[str, float] = {
    "perturbation_magnitude": 0.18,
    "replicate_consistency": 0.10,
    "method_consistency": 0.08,
    "stress_pathway_evidence": 0.12,
    "tissue_relevance": 0.10,
    "target_expression": 0.08,
    "known_mechanism": 0.08,
    "observed_data_agreement": 0.10,
    "external_evidence": 0.06,
    "uncertainty_penalty": 0.15,
    "ood_penalty": 0.20,
    "generated_only_penalty": 0.15,
    "conflicting_evidence_penalty": 0.15,
}


@dataclass(frozen=True, slots=True)
class PrioritizationConfig:
    config_version: str = "msp-v1"
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    ood_abstention_threshold: OodStatus = OodStatus.HIGH


@dataclass(frozen=True, slots=True)
class EvidenceBundle:
    tissue_id: str
    pathway_id: str | None
    evidence_kinds: tuple[str, ...]
    components: dict[str, float | None]
    contradictory_notes: tuple[str, ...] = ()
    ood_status: OodStatus = OodStatus.NONE
    minimum_evidence_met: bool = True


@dataclass(frozen=True, slots=True)
class ComponentContribution:
    name: str
    weight: float
    value: float | None
    present: bool
    contribution: float


@dataclass
class PrioritizationResult:
    score: float | None
    abstained: bool
    abstention_reason: str | None
    config_version: str
    weights_provisional: bool
    evidence_kinds: list[str]
    ood_status: str
    uncertainty_level: str
    interpretation: str
    contributions: list[ComponentContribution]
    contradictory_evidence: list[str]
    provenance: dict[str, Any]
    limitations: list[str]

    def narrative_fragments(self) -> list[str]:
        fragments: list[str] = []
        if self.abstained:
            fragments.append(
                f"Prioritization abstained: {self.abstention_reason or 'insufficient evidence'}."
            )
            return fragments
        fragments.append(
            f"Molecular safety-prioritization score {self.score:.3f} for expert review "
            f"(not a clinical risk estimate)."
        )
        fragments.append(
            f"Evidence kinds: {', '.join(self.evidence_kinds)}; OOD status: {self.ood_status}."
        )
        return fragments


@dataclass
class SensitivityResult:
    base_score: float | None
    variants: list[dict[str, Any]]
