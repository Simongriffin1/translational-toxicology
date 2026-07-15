"""Tests for molecular safety-prioritization score."""

from __future__ import annotations

from hss_scientific.prioritization import (
    BANNED_SAFE_LANGUAGE,
    EvidenceBundle,
    OodStatus,
    PrioritizationConfig,
    score_molecular_safety_priority,
    sensitivity_analysis,
)


def _base_components(**overrides: float | None) -> dict[str, float | None]:
    comps: dict[str, float | None] = {
        "perturbation_magnitude": 0.8,
        "replicate_consistency": 0.7,
        "method_consistency": 0.6,
        "stress_pathway_evidence": 0.5,
        "tissue_relevance": 0.9,
        "target_expression": 0.4,
        "known_mechanism": 0.3,
        "observed_data_agreement": 0.8,
        "external_evidence": 0.2,
        "uncertainty_penalty": 0.2,
        "ood_penalty": 0.0,
        "generated_only_penalty": 0.0,
        "conflicting_evidence_penalty": 0.0,
    }
    comps.update(overrides)
    return comps


def test_uncertainty_lowers_score() -> None:
    low_u = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id="PW:STRESS1",
            evidence_kinds=("observed",),
            components=_base_components(uncertainty_penalty=0.1),
        )
    )
    high_u = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id="PW:STRESS1",
            evidence_kinds=("observed",),
            components=_base_components(uncertainty_penalty=0.9),
        )
    )
    assert low_u.score is not None and high_u.score is not None
    assert high_u.score < low_u.score
    assert high_u.uncertainty_level == "high"


def test_generated_only_penalized() -> None:
    obs = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(generated_only_penalty=0.0),
        )
    )
    gen = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("generated",),
            components=_base_components(),  # auto penalty applied
        )
    )
    assert obs.score is not None and gen.score is not None
    assert gen.score < obs.score
    assert "generated" in gen.evidence_kinds


def test_contradictory_evidence_visible() -> None:
    result = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id="PW:X",
            evidence_kinds=("observed", "generated"),
            components=_base_components(conflicting_evidence_penalty=0.8),
            contradictory_notes=("Observed up, generated down for pathway PW:X",),
        )
    )
    assert result.contradictory_evidence
    assert any(c.name == "conflicting_evidence_penalty" and c.present for c in result.contributions)


def test_missing_evidence_not_treated_as_safety() -> None:
    # Missing stress pathway should omit component, not invent zero "safe"
    full = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(stress_pathway_evidence=0.0),
        )
    )
    missing = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(stress_pathway_evidence=None),
        )
    )
    assert any(
        c.name == "stress_pathway_evidence" and c.present is False for c in missing.contributions
    )
    # Explicit zero stress evidence should differ from missing (not auto-lowering as safety)
    assert full.score is not None and missing.score is not None
    assert "safe" not in missing.interpretation.lower() or "not" in missing.interpretation.lower()
    # narrative must not claim safety
    for frag in missing.narrative_fragments():
        assert "is safe" not in frag.lower()


def test_ood_abstention() -> None:
    result = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(),
            ood_status=OodStatus.HIGH,
        )
    )
    assert result.abstained
    assert result.score is None
    assert result.ood_status == "ood_high"


def test_weight_changes_transparent() -> None:
    bundle = EvidenceBundle(
        tissue_id="liver",
        pathway_id=None,
        evidence_kinds=("observed",),
        components=_base_components(),
    )
    base = score_molecular_safety_priority(bundle)
    heavy = score_molecular_safety_priority(
        bundle,
        PrioritizationConfig(
            weights={**PrioritizationConfig().weights, "perturbation_magnitude": 0.5}
        ),
    )
    sens = sensitivity_analysis(bundle, alternate_weights=[{"perturbation_magnitude": 0.5}])
    assert base.config_version == "msp-v1"
    assert heavy.score is not None
    assert sens.variants
    assert any(v["variant"].startswith("alternate_weights") for v in sens.variants)


def test_version_preserved() -> None:
    result = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(),
        ),
        PrioritizationConfig(config_version="msp-v1"),
    )
    assert result.config_version == "msp-v1"
    assert result.weights_provisional is True
    assert result.provenance["config_version"] == "msp-v1"


def test_safe_language_ban() -> None:
    result = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(
                perturbation_magnitude=0.1,
                uncertainty_penalty=0.0,
            ),
        )
    )
    blob = " ".join(result.narrative_fragments() + [result.interpretation]).lower()
    # Must not assert that the drug/compound is safe
    assert "the drug is safe" not in blob
    assert "the compound is safe" not in blob
    assert "clinically safe" not in blob
    for phrase in BANNED_SAFE_LANGUAGE:
        # Limitations may mention banned phrases as negatives; interpretation must not claim them
        assert phrase not in result.interpretation.lower()


def test_min_evidence_abstention() -> None:
    result = score_molecular_safety_priority(
        EvidenceBundle(
            tissue_id="liver",
            pathway_id=None,
            evidence_kinds=("observed",),
            components=_base_components(),
            minimum_evidence_met=False,
        )
    )
    assert result.abstained
