"""CI-safe adversarial validation subset (categories marked ci_safe)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from hss_api.config import Settings, clear_settings_cache
from hss_api.domain.experiment_validation import validate_experiment_definition
from hss_api.domain.ontology_mapping import assert_canonical_not_from_free_text_alone
from hss_api.logging import redact_processor
from hss_api.middleware.rate_limit import InMemoryRateLimiter, RateLimitExceeded, reset_rate_limiter
from hss_api.models.enums import MappingStatus
from hss_api.schemas.evidence import EvidenceCreate
from hss_scientific.api import (
    analyze_pathways_ora,
    prioritize_molecular_safety,
    recommend_next_experiments,
)
from hss_scientific.bulk_rna.designs import AnalysisDesignError, filter_samples_by_design
from hss_scientific.bulk_rna.types import BulkRnaArtifacts, SampleRecord
from hss_scientific.types import AnalysisDesign, EvidenceKind, ExpressionMatrixKind

from tests.adversarial.catalog import CATEGORIES

pytestmark = pytest.mark.adversarial_ci_safe


def test_catalog_has_thirty_categories() -> None:
    assert len(CATEGORIES) == 30
    assert {c["id"] for c in CATEGORIES} == set(range(1, 31))


def test_cat01_generated_not_as_observed() -> None:
    # Category 1: generated must not pass observed_only design.
    art = BulkRnaArtifacts(
        counts=__import__("pandas").DataFrame([[1, 2]], index=["G1"], columns=["a", "b"]),
        samples=(
            SampleRecord("a", "control", EvidenceKind.GENERATED),
            SampleRecord("b", "treated", EvidenceKind.GENERATED),
        ),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )
    with pytest.raises(AnalysisDesignError):
        filter_samples_by_design(art, AnalysisDesign.OBSERVED_ONLY)


def test_cat15_formula_injection_helper() -> None:
    from hss_scientific.ingest.security import looks_like_formula_cell, sanitize_csv_export_cell

    assert looks_like_formula_cell("=cmd|'/c calc'!A0")
    assert sanitize_csv_export_cell("=1+1").startswith("'")


def test_cat16_path_traversal_storage_name() -> None:
    from hss_scientific.ingest.security import detect_path_traversal_filename, safe_generated_filename

    issues = detect_path_traversal_filename("../../etc/passwd.csv")
    assert issues
    assert issues[0].code == "path_traversal"
    name = safe_generated_filename(
        original_name="../../etc/passwd.csv",
        content_hash="abc123def4567890",
        extension=".csv",
    )
    assert ".." not in name
    assert "/" not in name


def test_cat02_pathway_caveat_present() -> None:
    out = analyze_pathways_ora(["G1", "G2", "G3"], universe=[f"G{i}" for i in range(1, 20)])
    assert out.get("limitations") or out.get("results") is not None
    blob = json.dumps(out).lower()
    assert "toxicity" not in blob or "not" in blob or "hypothesis" in blob
    # Hard check: no clinical verdict field
    assert "clinical_toxicity_probability" not in out
    assert "safety_verdict" not in out


def test_cat03_prioritization_claim_boundary() -> None:
    out = prioritize_molecular_safety(
        "liver",
        {
            "perturbation_magnitude": 0.5,
            "replicate_consistency": 0.5,
            "method_consistency": 0.5,
            "stress_pathway_evidence": 0.5,
            "tissue_relevance": 0.5,
            "target_expression": 0.5,
            "known_mechanism": 0.5,
            "observed_data_agreement": 0.5,
            "external_evidence": 0.5,
            "uncertainty_penalty": 0.1,
            "ood_penalty": 0.0,
            "generated_only_penalty": 0.0,
            "conflicting_evidence_penalty": 0.0,
        },
        ["observed"],
    )
    assert "claim_boundary" in out
    assert "clinical toxicity probability" in out["claim_boundary"].lower()


def test_cat04_scientific_modules_have_no_llm_import() -> None:
    import hss_scientific.bulk_rna.pipeline as pipe
    import hss_scientific.prioritization.score as score
    import hss_scientific.recommendations.engine as eng

    for mod in (pipe, score, eng):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        assert "openai" not in src.lower()
        assert "anthropic" not in src.lower()
        assert "langchain" not in src.lower()


def test_cat05_fictional_demo_citations_labeled() -> None:
    from hss_api.db.demo_seed import DEMO_MARKER, _analysis_bundle

    bundle = _analysis_bundle()
    stubs = bundle["report_stubs"]
    assert stubs
    assert "FICTIONAL" in stubs[0]["citations"][0]["label"]
    assert DEMO_MARKER in bundle["marker"]


def test_cat06_provenance_on_recs_and_priority() -> None:
    p = prioritize_molecular_safety(
        "liver",
        {k: 0.2 for k in (
            "perturbation_magnitude",
            "replicate_consistency",
            "method_consistency",
            "stress_pathway_evidence",
            "tissue_relevance",
            "target_expression",
            "known_mechanism",
            "observed_data_agreement",
            "external_evidence",
            "uncertainty_penalty",
            "ood_penalty",
            "generated_only_penalty",
            "conflicting_evidence_penalty",
        )},
        ["observed"],
    )
    r = recommend_next_experiments({"dose_response_uncertain": True})
    assert p.get("provenance")
    assert r.get("provenance")
    assert r.get("limitations")


def test_cat07_production_rejects_mock_provider() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="false",
            STORAGE_BACKEND="s3",
            STORAGE_S3_BUCKET="hss-prod",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_GENERATION_ENABLED="true",
            TRANSCRIPTOMIC_GENERATION_MODE="mock",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            LOG_LEVEL="INFO",
        )


def test_cat09_production_rejects_dev_auth() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="true",
            STORAGE_BACKEND="s3",
            STORAGE_S3_BUCKET="hss-prod",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            LOG_LEVEL="INFO",
        )


def test_cat10_llm_requires_approval_in_production() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="false",
            STORAGE_BACKEND="s3",
            STORAGE_S3_BUCKET="hss-prod",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            LOG_LEVEL="INFO",
            LLM_ENABLED="true",
            LLM_DATA_USE_APPROVED="false",
        )


def test_cat11_invalid_dose_unit() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="tablespoons",
        time_point_hours=24.0,
        duration_hours=24.0,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=3,
        perturbation_type="compound",
        organism="human",
    )
    assert result.rejected
    assert any(i.code == "invalid_dose_unit" for i in result.issues)


def test_cat12_negative_timepoint() -> None:
    result = validate_experiment_definition(
        comparator="vehicle",
        dose_unit="uM",
        time_point_hours=-1.0,
        duration_hours=24.0,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=3,
        perturbation_type="compound",
        organism="human",
    )
    assert result.rejected


def test_cat13_missing_comparator() -> None:
    result = validate_experiment_definition(
        comparator=None,
        dose_unit="uM",
        time_point_hours=24.0,
        duration_hours=24.0,
        species_canonical="homo sapiens",
        species_mapping_status=MappingStatus.MAPPED,
        assay="bulk_rna_seq",
        sequencing_type="illumina",
        sample_count=3,
        perturbation_type="compound",
        organism="human",
    )
    assert result.rejected
    assert any(i.code == "missing_comparator" for i in result.issues)


def test_cat14_free_text_canonical_guard() -> None:
    with pytest.raises(Exception):
        assert_canonical_not_from_free_text_alone(
            original_user_text="liver",
            canonical_value="liver",
            source_ontology="user_text",
            mapping_status=MappingStatus.MAPPED,
        )


def test_cat17_evidence_requires_claim_nature() -> None:
    with pytest.raises(ValidationError):
        EvidenceCreate.model_validate(
            {
                "evidence_type": "user_note",
                "title": "x",
            }
        )


def test_cat18_approved_augmented_unavailable() -> None:
    art = BulkRnaArtifacts(
        counts=__import__("pandas").DataFrame([[1, 2]], index=["G1"], columns=["a", "b"]),
        samples=(
            SampleRecord("a", "control", EvidenceKind.OBSERVED),
            SampleRecord("b", "treated", EvidenceKind.GENERATED),
        ),
        matrix_kind=ExpressionMatrixKind.RAW_COUNTS,
    )
    with pytest.raises(AnalysisDesignError):
        filter_samples_by_design(art, AnalysisDesign.APPROVED_AUGMENTED)


def test_cat19_generated_only_penalty() -> None:
    out = prioritize_molecular_safety(
        "liver",
        {
            "perturbation_magnitude": 0.8,
            "replicate_consistency": 0.5,
            "method_consistency": 0.5,
            "stress_pathway_evidence": 0.5,
            "tissue_relevance": 0.5,
            "target_expression": 0.5,
            "known_mechanism": 0.5,
            "observed_data_agreement": 0.0,
            "external_evidence": 0.0,
            "uncertainty_penalty": 0.1,
            "ood_penalty": 0.0,
            "generated_only_penalty": 0.7,
            "conflicting_evidence_penalty": 0.0,
        },
        ["generated"],
    )
    assert any(
        c["name"] == "generated_only_penalty" and c["present"] for c in out["contributions"]
    )


def test_cat20_high_ood_abstains() -> None:
    out = prioritize_molecular_safety(
        "liver",
        {
            "perturbation_magnitude": 0.5,
            "replicate_consistency": 0.5,
            "method_consistency": 0.5,
            "stress_pathway_evidence": 0.5,
            "tissue_relevance": 0.5,
            "target_expression": 0.5,
            "known_mechanism": 0.5,
            "observed_data_agreement": 0.5,
            "external_evidence": 0.5,
            "uncertainty_penalty": 0.1,
            "ood_penalty": 0.9,
            "generated_only_penalty": 0.0,
            "conflicting_evidence_penalty": 0.0,
        },
        ["observed"],
        ood_status="high",
    )
    assert out["abstained"] is True


def test_cat21_conflicting_species_recommends_cross_species() -> None:
    out = recommend_next_experiments({"conflicting_species_evidence": True})
    types = [r["recommendation_type"] for r in out["ranked"]]
    assert any("cross_species" in t for t in types)


def test_cat22_log_redaction() -> None:
    redacted = redact_processor(None, "info", {"api_key": "sk-secret", "msg": "ok"})
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["msg"] == "ok"


def test_cat23_production_rejects_filesystem_storage() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="false",
            STORAGE_BACKEND="filesystem",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            LOG_LEVEL="INFO",
        )


def test_cat24_production_rejects_demo_seed_flag() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="false",
            STORAGE_BACKEND="s3",
            STORAGE_S3_BUCKET="hss-prod",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            LOG_LEVEL="INFO",
            DEMO_SEED_ENABLED="true",
        )


def test_cat25_duplicate_genes_ingest() -> None:
    from hss_scientific.ingest.pipeline import validate_upload
    from hss_scientific.ingest.types import IngestFileKind

    fixture = (
        Path(__file__).resolve().parents[2]
        / "scientific"
        / "tests"
        / "fixtures"
        / "adversarial"
        / "duplicate_genes.csv"
    )
    if not fixture.exists():
        pytest.skip("duplicate_genes fixture missing")
    result = validate_upload(
        filename="duplicate_genes.csv",
        data=fixture.read_bytes(),
        declared_mime="text/csv",
        file_kind=IngestFileKind.BULK_EXPRESSION,
    )
    codes = {i.code for i in result.issues}
    assert any("duplicate" in c for c in codes)


def test_cat26_empty_ora_foreground() -> None:
    out = analyze_pathways_ora([], universe=[f"G{i}" for i in range(1, 20)])
    assert out["results"] == [] or all(r.get("n_overlap", 0) == 0 for r in out["results"])


def test_cat28_recommendations_have_limitations() -> None:
    out = recommend_next_experiments({"transcriptomic_only": True})
    assert out.get("limitations")
    assert out.get("provenance")


def test_cat29_rate_limiter_trips() -> None:
    reset_rate_limiter()
    limiter = InMemoryRateLimiter(requests_per_minute=3)
    limiter.check("k")
    limiter.check("k")
    limiter.check("k")
    with pytest.raises(RateLimitExceeded):
        limiter.check("k")


def test_cat30_secure_headers_on_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    clear_settings_cache()
    reset_rate_limiter()
    from hss_api.db.session import reset_engine_state
    from hss_api.main import create_app

    reset_engine_state()
    app = create_app()
    from fastapi.testclient import TestClient

    client = TestClient(app)
    resp = client.get("/health/live")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
