"""Molecular safety-prioritization scoring (msp-v1)."""

from __future__ import annotations

from typing import Any

from hss_scientific.prioritization.types import (
    BANNED_SAFE_LANGUAGE,
    DEFAULT_WEIGHTS,
    PENALTY_COMPONENTS,
    POSITIVE_COMPONENTS,
    ComponentContribution,
    EvidenceBundle,
    OodStatus,
    PrioritizationConfig,
    PrioritizationResult,
    SensitivityResult,
)
from hss_scientific.provenance import ProvenanceRecord, sha256_text, utc_now_iso

_OOD_SEVERITY = {
    OodStatus.NONE: 0,
    OodStatus.LOW: 1,
    OodStatus.MODERATE: 2,
    OodStatus.HIGH: 3,
}


def score_molecular_safety_priority(
    bundle: EvidenceBundle,
    config: PrioritizationConfig | None = None,
) -> PrioritizationResult:
    cfg = config or PrioritizationConfig()
    components = dict(bundle.components)

    if "generated" in bundle.evidence_kinds and "observed" not in bundle.evidence_kinds:
        components["generated_only_penalty"] = 1.0

    abstention_reason = _abstention_reason(bundle, components)
    contributions = _build_contributions(components, cfg.weights)

    if abstention_reason:
        return PrioritizationResult(
            score=None,
            abstained=True,
            abstention_reason=abstention_reason,
            config_version=cfg.config_version,
            weights_provisional=True,
            evidence_kinds=list(bundle.evidence_kinds),
            ood_status=_ood_label(bundle.ood_status),
            uncertainty_level=_uncertainty_level(components.get("uncertainty_penalty")),
            interpretation=(
                "No prioritization score emitted. This is not evidence of safety. "
                "The score is not a clinical risk estimate."
            ),
            contributions=contributions,
            contradictory_evidence=list(bundle.contradictory_notes),
            provenance=_provenance(bundle, cfg),
            limitations=_limitations(),
        )

    score = _compute_score(components, cfg.weights)
    return PrioritizationResult(
        score=score,
        abstained=False,
        abstention_reason=None,
        config_version=cfg.config_version,
        weights_provisional=True,
        evidence_kinds=list(bundle.evidence_kinds),
        ood_status=_ood_label(bundle.ood_status),
        uncertainty_level=_uncertainty_level(components.get("uncertainty_penalty")),
        interpretation=(
            f"Prioritization score {score:.3f} supports experiment selection and expert review. "
            "This is not a clinical risk estimate and must not be interpreted as safe."
        ),
        contributions=contributions,
        contradictory_evidence=list(bundle.contradictory_notes),
        provenance=_provenance(bundle, cfg),
        limitations=_limitations(),
    )


def sensitivity_analysis(
    bundle: EvidenceBundle,
    *,
    alternate_weights: list[dict[str, float]] | None = None,
    config: PrioritizationConfig | None = None,
) -> SensitivityResult:
    base_cfg = config or PrioritizationConfig()
    base = score_molecular_safety_priority(bundle, base_cfg)
    variants: list[dict[str, Any]] = []

    alt_list = list(alternate_weights or [])
    for comp in POSITIVE_COMPONENTS:
        if comp in bundle.components and bundle.components[comp] is not None:
            shifted = dict(base_cfg.weights)
            shifted[comp] = min(shifted.get(comp, 0.0) + 0.1, 1.0)
            alt_list.append(shifted)

    for idx, weights in enumerate(alt_list):
        alt_cfg = PrioritizationConfig(
            config_version=base_cfg.config_version,
            weights={**base_cfg.weights, **weights},
            ood_abstention_threshold=base_cfg.ood_abstention_threshold,
        )
        alt = score_molecular_safety_priority(bundle, alt_cfg)
        delta = None
        if base.score is not None and alt.score is not None:
            delta = alt.score - base.score
        variants.append(
            {
                "variant": f"alternate_weights_{idx}",
                "score": alt.score,
                "delta_score": delta,
                "weights": dict(alt_cfg.weights),
            }
        )

    return SensitivityResult(base_score=base.score, variants=variants)


def _abstention_reason(bundle: EvidenceBundle, components: dict[str, float | None]) -> str | None:
    if not bundle.minimum_evidence_met:
        return "minimum evidence package not met"
    if _OOD_SEVERITY[bundle.ood_status] >= _OOD_SEVERITY[OodStatus.HIGH]:
        return "out-of-distribution severity exceeds abstention threshold"
    has_perturbation = components.get("perturbation_magnitude") is not None
    if not has_perturbation:
        return "no transcriptomic perturbation evidence present"
    return None


def _compute_score(components: dict[str, float | None], weights: dict[str, float]) -> float:
    present_pos = [
        (name, float(value))
        for name in POSITIVE_COMPONENTS
        if (value := components.get(name)) is not None
    ]
    pos_mass = sum(weights.get(name, 0.0) for name, _ in present_pos)
    positive_sum = 0.0
    if present_pos and pos_mass > 0:
        for name, value in present_pos:
            w = weights.get(name, 0.0) / pos_mass
            positive_sum += w * value

    penalty_sum = 0.0
    for name in PENALTY_COMPONENTS:
        val = components.get(name)
        if val is not None:
            penalty_sum += weights.get(name, 0.0) * float(val)

    raw = positive_sum - penalty_sum
    return float(max(0.0, min(1.0, raw)))


def _build_contributions(
    components: dict[str, float | None],
    weights: dict[str, float],
) -> list[ComponentContribution]:
    contribs: list[ComponentContribution] = []
    for name in (*POSITIVE_COMPONENTS, *PENALTY_COMPONENTS):
        val = components.get(name)
        present = val is not None
        w = weights.get(name, DEFAULT_WEIGHTS.get(name, 0.0))
        contribution = 0.0
        if present and val is not None:
            if name in PENALTY_COMPONENTS:
                contribution = -w * float(val)
            else:
                contribution = w * float(val)
        contribs.append(
            ComponentContribution(
                name=name,
                weight=w,
                value=val,
                present=present,
                contribution=contribution,
            )
        )
    return contribs


def _uncertainty_level(penalty: float | None) -> str:
    if penalty is None:
        return "unknown"
    if penalty >= 0.7:
        return "high"
    if penalty >= 0.4:
        return "moderate"
    return "low"


def _ood_label(status: OodStatus) -> str:
    if status == OodStatus.NONE:
        return "in_distribution"
    return f"ood_{status.value}"


def _provenance(bundle: EvidenceBundle, cfg: PrioritizationConfig) -> dict[str, Any]:
    return ProvenanceRecord(
        method_name="molecular_safety_prioritization",
        method_version=cfg.config_version,
        config_version=cfg.config_version,
        input_hashes=(sha256_text(bundle.tissue_id + "|" + ",".join(bundle.evidence_kinds)),),
        processing_steps=("msp_v1_score", "abstention_check", "provenance_recording"),
        timestamp_utc=utc_now_iso(),
    ).to_dict()


def _limitations() -> list[str]:
    return [
        "Prioritization scores are not clinical toxicity probabilities.",
        "Low scores must not be described as evidence of safety.",
        "Weights are provisional and subject to sensitivity analysis.",
    ]


__all__ = [
    "BANNED_SAFE_LANGUAGE",
    "EvidenceBundle",
    "OodStatus",
    "PrioritizationConfig",
    "score_molecular_safety_priority",
    "sensitivity_analysis",
]
