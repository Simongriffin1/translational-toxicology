"""Offline pathway enrichment tests."""

from __future__ import annotations

import pytest

from hss_scientific.pathway import (
    LocalFixturePathwayProvider,
    ReactomeCompatibleProvider,
    run_ora,
    run_ranked_enrichment,
)
from hss_scientific.pathway.types import EffectDirection, PathwayMethod


def test_ora_known_enriched_pathway() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    foreground = ["G1", "G2", "G3", "G4", "G5", "G6", "G7"]
    result = run_ora(foreground, universe, provider, filter_description="top genes p<0.05")
    stress = next(r for r in result.results if r.pathway_id == "PW:STRESS1")
    null = next(r for r in result.results if r.pathway_id == "PW:NULL1")
    assert stress.raw_p_value < null.raw_p_value
    assert stress.direction == EffectDirection.NOT_APPLICABLE.value
    assert stress.evidence_classification.endswith("not_toxicity_proof")
    for r in result.results:
        assert 0.0 <= r.adjusted_p_value <= 1.0
        assert r.adjusted_p_value + 1e-12 >= r.raw_p_value
    assert result.source_version == "fixture-v1"
    assert "filter" in " ".join(stress.limitations).lower() or "Foreground" in " ".join(
        stress.limitations
    )


def test_ora_null_fixture() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    # Foreground unrelated to stress pathway
    foreground = ["G20", "G25", "G26", "G27"]
    result = run_ora(foreground, universe, provider)
    stress = next(r for r in result.results if r.pathway_id == "PW:STRESS1")
    assert stress.n_overlap == 0
    assert stress.raw_p_value > 0.5


def test_incorrect_gene_universe_detection() -> None:
    provider = LocalFixturePathwayProvider()
    with pytest.raises(ValueError, match="subset"):
        run_ora(["G1", "GX"], ["G1", "G2", "G3"], provider)


def test_ora_no_direction_claim() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    result = run_ora(["G1", "G2", "G3", "G4", "G5"], universe, provider)
    assert all(r.direction == EffectDirection.NOT_APPLICABLE.value for r in result.results)


def test_ranked_directional() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    # High scores for stress genes
    scores = []
    for g in universe:
        if g in {"G1", "G2", "G3", "G4", "G5"}:
            scores.append(5.0)
        else:
            scores.append(0.0)
    result = run_ranked_enrichment(universe, scores, universe, provider)
    stress = next(r for r in result.results if r.pathway_id == "PW:STRESS1")
    assert stress.method == PathwayMethod.RANKED.value
    assert stress.direction == EffectDirection.UP.value
    assert stress.raw_p_value < 0.05


def test_ranked_universe_must_match() -> None:
    provider = LocalFixturePathwayProvider()
    with pytest.raises(ValueError, match="exactly the gene universe"):
        run_ranked_enrichment(["G1", "G2"], [1.0, 2.0], ["G1", "G2", "G3"], provider)


def test_reactome_stub_offline() -> None:
    provider = ReactomeCompatibleProvider()
    meta = provider.metadata()
    assert meta["live_api"] is False
    collection = provider.get_collection()
    assert collection.source_version
    with pytest.raises(NotImplementedError):
        ReactomeCompatibleProvider(allow_live=True)


def test_pathway_size_warning() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    result = run_ora(["G1", "G2", "G3"], universe, provider)
    tiny = next(r for r in result.results if r.pathway_id == "PW:TINY")
    assert tiny.warnings
    assert any("below" in w for w in tiny.warnings)


def test_golden_stable_ora() -> None:
    provider = LocalFixturePathwayProvider()
    universe = [f"G{i}" for i in range(30)]
    foreground = ["G1", "G2", "G3", "G4", "G5"]
    a = run_ora(foreground, universe, provider)
    b = run_ora(foreground, universe, provider)
    assert [r.pathway_id for r in a.results] == [r.pathway_id for r in b.results]
    assert [r.adjusted_p_value for r in a.results] == [r.adjusted_p_value for r in b.results]
