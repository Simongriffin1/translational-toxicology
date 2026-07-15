from hss_scientific import (
    analyze_pathways_ora,
    package_info,
    prioritize_molecular_safety,
    recommend_next_experiments,
    summarize_numeric_vector,
)
import pytest

from fixtures_bulk import fixture_strong_effect
from hss_scientific.api import analyze_bulk_rna


def test_package_info() -> None:
    info = package_info()
    assert info["name"] == "hss-scientific"
    assert info["version"] == "0.1.0"


def test_summarize_numeric_vector() -> None:
    summary = summarize_numeric_vector([1.0, 2.0, 3.0, 4.0])
    assert summary["count"] == 4
    assert summary["mean"] == 2.5
    assert summary["minimum"] == 1.0
    assert summary["maximum"] == 4.0


def test_summarize_rejects_empty() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        summarize_numeric_vector([])


def test_api_analyze_bulk_rna() -> None:
    art = fixture_strong_effect()
    samples = [
        {
            "sample_id": s.sample_id,
            "group": s.group,
            "evidence_kind": s.evidence_kind.value,
        }
        for s in art.samples
    ]
    out = analyze_bulk_rna(art.counts, samples, design="observed_only")
    assert out["method_name"]
    assert out["de_table"]
    assert out["provenance"]


def test_api_pathway_ora() -> None:
    universe = [f"G{i}" for i in range(30)]
    out = analyze_pathways_ora(["G1", "G2", "G3", "G4", "G5"], universe)
    assert out["results"]
    assert out["config_version"] == "pathway-ora-v1"


def test_api_prioritize() -> None:
    out = prioritize_molecular_safety(
        "liver",
        {
            "perturbation_magnitude": 0.7,
            "replicate_consistency": 0.5,
            "tissue_relevance": 0.9,
            "uncertainty_penalty": 0.2,
        },
        ["observed"],
    )
    assert out["config_version"] == "msp-v1"
    assert "toxicity probability" in out["claim_boundary"]


def test_api_recommend() -> None:
    out = recommend_next_experiments({"dose_response_uncertain": True})
    assert out["ranked"]
    assert out["config_version"] == "exp-rec-v1"
