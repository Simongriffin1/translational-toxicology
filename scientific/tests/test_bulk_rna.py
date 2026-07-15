"""Golden / unit tests for bulk RNA QC + DE."""

from __future__ import annotations

import numpy as np
import pytest

from fixtures_bulk import (
    fixture_batch_only,
    fixture_duplicates,
    fixture_generated_vs_observed,
    fixture_low_n,
    fixture_outlier,
    fixture_strong_effect,
    fixture_true_null,
    fixture_unbalanced,
)
from hss_scientific.bulk_rna import (
    PIPELINE_STAGE_ORDER,
    AnalysisDesignError,
    BulkRnaConfig,
    run_bulk_rna_pipeline,
)
from hss_scientific.bulk_rna.types import BulkRnaResult
from hss_scientific.types import AnalysisDesign, ExpressionMatrixKind


def test_pipeline_stages_complete() -> None:
    result = run_bulk_rna_pipeline(fixture_strong_effect(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    logged = {s.stage for s in result.stages}
    for stage in PIPELINE_STAGE_ORDER:
        assert stage in logged


def test_strong_effect_direction_and_ranking() -> None:
    result = run_bulk_rna_pipeline(fixture_strong_effect(0), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    de = result.de_table.set_index("gene")
    for g in ["G0", "G1", "G2", "G3", "G4"]:
        assert de.loc[g, "log2_fold_change"] > 0
    top = result.de_table.head(5)["gene"].tolist()
    assert any(g in top for g in ["G0", "G1", "G2", "G3", "G4"])
    assert (result.de_table["p_adj"] >= result.de_table["p_value"] - 1e-12).all()
    # Stable ranking: rerun identical
    result2 = run_bulk_rna_pipeline(fixture_strong_effect(0), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result2, BulkRnaResult)
    assert result.de_table["gene"].tolist() == result2.de_table["gene"].tolist()
    assert np.allclose(result.de_table["p_adj"], result2.de_table["p_adj"])


def test_true_null_fpr_behavior() -> None:
    result = run_bulk_rna_pipeline(fixture_true_null(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    # At FDR 0.05 on a true null with small synthetic N, expect few/no discoveries
    n_sig = int((result.de_table["p_adj"] < 0.05).sum())
    assert n_sig <= max(2, int(0.1 * len(result.de_table)))


def test_batch_warning() -> None:
    result = run_bulk_rna_pipeline(fixture_batch_only(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    assert any("batch" in w.lower() for w in result.warnings)


def test_unbalanced_and_low_n_warnings() -> None:
    u = run_bulk_rna_pipeline(fixture_unbalanced(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(u, BulkRnaResult)
    assert any("unbalanced" in w.lower() for w in u.warnings)
    low = run_bulk_rna_pipeline(fixture_low_n(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(low, BulkRnaResult)
    assert any("low sample size" in w.lower() for w in low.warnings)


def test_duplicates_flagged() -> None:
    result = run_bulk_rna_pipeline(fixture_duplicates(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    assert any("duplicate" in w.lower() for w in result.warnings)


def test_outlier_flagged_not_removed() -> None:
    result = run_bulk_rna_pipeline(fixture_outlier(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    assert any("outlier" in w.lower() for w in result.warnings)
    assert result.removed_samples == []
    assert "t3" in result.sample_qc["sample_id"].astype(str).tolist()


def test_no_silent_sample_removal() -> None:
    cfg = BulkRnaConfig(remove_sample_ids=("t3",))
    result = run_bulk_rna_pipeline(fixture_strong_effect(), AnalysisDesign.OBSERVED_ONLY, cfg)
    assert isinstance(result, BulkRnaResult)
    assert result.removed_samples == ["t3"]
    assert "t3" not in result.sample_qc["sample_id"].astype(str).tolist()


def test_augmented_unavailable() -> None:
    with pytest.raises(AnalysisDesignError, match="unavailable"):
        run_bulk_rna_pipeline(fixture_generated_vs_observed(), AnalysisDesign.APPROVED_AUGMENTED)


def test_no_silent_mixing_observed_only() -> None:
    with pytest.raises(AnalysisDesignError):
        # observed_only on mixed set filters to observed — that should work
        # Mixing into a single DE without design is prevented by design enum.
        run_bulk_rna_pipeline(fixture_strong_effect(), AnalysisDesign.GENERATED_ONLY)


def test_side_by_side_keeps_labels() -> None:
    results = run_bulk_rna_pipeline(fixture_generated_vs_observed(), AnalysisDesign.SIDE_BY_SIDE)
    assert isinstance(results, dict)
    assert set(results) == {"observed", "generated"}
    assert results["observed"].evidence_kinds_used == ["observed"]
    assert results["generated"].evidence_kinds_used == ["generated"]


def test_generated_only() -> None:
    art = fixture_generated_vs_observed()
    result = run_bulk_rna_pipeline(art, AnalysisDesign.GENERATED_ONLY)
    assert isinstance(result, BulkRnaResult)
    assert result.evidence_kinds_used == ["generated"]
    assert any("generated" in lim.lower() for lim in result.limitations)


def test_rejects_incompatible_raw_method_label() -> None:
    art = fixture_strong_effect()
    # Non-integer values labeled as raw_counts must fail closed
    bad = art.counts.astype(float) + 0.5
    from hss_scientific.bulk_rna.types import BulkRnaArtifacts

    bad_art = BulkRnaArtifacts(
        counts=bad,
        samples=art.samples,
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )
    with pytest.raises(ValueError, match="non-integer"):
        run_bulk_rna_pipeline(bad_art, AnalysisDesign.OBSERVED_ONLY)


def test_outputs_include_viz_and_provenance() -> None:
    result = run_bulk_rna_pipeline(fixture_strong_effect(), AnalysisDesign.OBSERVED_ONLY)
    assert isinstance(result, BulkRnaResult)
    assert not result.volcano.empty
    assert not result.effect_sizes.empty
    assert not result.pca.empty
    assert not result.library_sizes.empty
    assert result.provenance["method_version"] == "bulk-de-v1"
    assert result.config_version == "bulk-de-v1"
