"""Integration tests for REAL_ANALYSIS AnalysisRun pipeline wiring."""

from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hss_api.models.enums import AnalysisRunMode, AnalysisStageName, AnalysisStageStatus
from hss_api.repositories.analysis_runs import AnalysisRunRepository
from hss_api.services.analysis_pipeline import (
    classify_legacy_mode_from_row,
    normalize_analysis_configuration,
    validate_analysis_configuration,
)

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "adversarial"


def _auth(email: str, org_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(org_id),
    }


def _create_project(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/projects",
        headers=headers,
        json={"name": "Pipeline Project", "development_stage": "discovery"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _upload_dataset(
    client: TestClient, headers: dict[str, str], project_id: str
) -> str:
    wizard = client.post(
        f"/projects/{project_id}/datasets/wizard",
        headers=headers,
        json={
            "name": "Real pipeline bulk",
            "claim_nature": "observed",
            "evidence_type": "public_dataset",
        },
    )
    assert wizard.status_code == 201, wizard.text
    dataset_id = wizard.json()["dataset"]["id"]
    version_id = wizard.json()["version"]["id"]
    expr = (FIXTURES / "valid_expression.csv").read_bytes()
    meta = (FIXTURES / "valid_metadata.csv").read_bytes()
    upload = client.post(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/files",
        headers=headers,
        data={"file_kind": "bulk_expression"},
        files=[
            ("file", ("valid_expression.csv", BytesIO(expr), "text/csv")),
            ("metadata_file", ("valid_metadata.csv", BytesIO(meta), "text/csv")),
        ],
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["validation_status"] in {"passed", "passed_with_flags"}
    return version_id


def test_mode_validation_unit() -> None:
    ok = validate_analysis_configuration(
        {
            "treatment_group": "treated",
            "comparator_group": "control",
            "design": "observed_only",
            "confirmed": True,
        },
        require_confirmed=True,
    )
    assert ok["valid"] is True

    bad = validate_analysis_configuration(
        {
            "treatment_group": "treated",
            "comparator_group": "treated",
            "design": "not_a_design",
        }
    )
    assert bad["valid"] is False
    assert any("treatment_group" in e for e in bad["errors"])
    assert any("design" in e.lower() for e in bad["errors"])

    cfg = normalize_analysis_configuration({})
    assert cfg["design"] == "observed_only"
    assert cfg["pathway_method"] == "ora"


def test_migration_backfill_classifier() -> None:
    assert (
        classify_legacy_mode_from_row(
            {"fictional_demo": True}, ["demo_fixture_packaging"]
        )
        == AnalysisRunMode.FICTIONAL_DEMO.value
    )
    assert (
        classify_legacy_mode_from_row({}, ["qc", "differential_expression"])
        == AnalysisRunMode.LEGACY_UNCLASSIFIED.value
    )


def test_analysis_pipeline_real_inline_execute(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    version_id = _upload_dataset(client, headers, project_id)

    created = client.post(
        f"/projects/{project_id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "outcome": "pending",
            "dataset_version_ids": [version_id],
            "analysis_configuration": {
                "treatment_group": "treated",
                "comparator_group": "control",
                "group_column": "group",
                "design": "observed_only",
                "matrix_kind": "raw_counts",
                "pathway_method": "ora",
                "confirmed": True,
                "tissue_id": "liver",
            },
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "pending"
    assert body["run_mode"] == "REAL_ANALYSIS"
    assert body["expression_payload"] is None
    run_id = body["id"]

    stages = client.get(f"/projects/{project_id}/runs/{run_id}/stages", headers=headers)
    assert stages.status_code == 200
    assert len(stages.json()["items"]) >= 10

    started = client.post(
        f"/projects/{project_id}/runs/{run_id}/start", headers=headers
    )
    assert started.status_code == 200, started.text
    run = started.json()
    assert run["status"] in {"succeeded", "partial"}
    assert run["immutable"] is True
    assert run["qc_payload"] is not None
    assert run["expression_payload"] is not None
    genes = [g["gene_id"] for g in run["expression_payload"]["genes"]]
    assert "GENE_A" not in genes  # fixture genes only if data has them
    assert set(genes).issubset({"G1", "G2", "G3"})
    assert run["reproducibility"].get("fictional_demo") is False
    assert run["reproducibility"].get("engines_executed_on_project_data") is True
    assert "demo_fixture_packaging" not in run["processing_steps"]
    assert "differential_expression" in run["processing_steps"]
    assert run["pathway_payload"] is not None
    assert run["safety_payload"] is not None
    assert run["recommendations_payload"] is not None
    assert "FICTIONAL DEMO" not in (run.get("report_html") or "")

    stages_after = client.get(
        f"/projects/{project_id}/runs/{run_id}/stages", headers=headers
    ).json()["items"]
    by_name = {s["stage_name"]: s for s in stages_after}
    assert by_name[AnalysisStageName.QC.value]["status"] == AnalysisStageStatus.SUCCEEDED.value
    assert (
        by_name[AnalysisStageName.DIFFERENTIAL_EXPRESSION.value]["status"]
        == AnalysisStageStatus.SUCCEEDED.value
    )


def test_no_demo_fallback_on_real(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    denied = client.post(
        f"/projects/{project_id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "outcome": "succeeded",
            "dataset_version_ids": [],
        },
    )
    assert denied.status_code == 422


def test_failed_qc_stops_de(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    version_id = _upload_dataset(client, headers, project_id)
    created = client.post(
        f"/projects/{project_id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "dataset_version_ids": [version_id],
            "analysis_configuration": {
                "treatment_group": "does_not_exist",
                "comparator_group": "control",
                "group_column": "group",
                "design": "observed_only",
                "confirmed": True,
            },
        },
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]
    started = client.post(
        f"/projects/{project_id}/runs/{run_id}/start", headers=headers
    )
    assert started.status_code == 200, started.text
    run = started.json()
    assert run["status"] == "failed"
    assert run["expression_payload"] is None
    stages = {
        s["stage_name"]: s
        for s in client.get(
            f"/projects/{project_id}/runs/{run_id}/stages", headers=headers
        ).json()["items"]
    }
    # Bad design fails before or at loading/design — DE must not succeed.
    assert (
        stages[AnalysisStageName.DIFFERENTIAL_EXPRESSION.value]["status"]
        != AnalysisStageStatus.SUCCEEDED.value
    )


def test_ai_failure_preserves_de(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    monkeypatch,
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    version_id = _upload_dataset(client, headers, project_id)

    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("LLM_DATA_USE_APPROVED", "true")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()

    created = client.post(
        f"/projects/{project_id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "dataset_version_ids": [version_id],
            "analysis_configuration": {
                "treatment_group": "treated",
                "comparator_group": "control",
                "design": "observed_only",
                "confirmed": True,
                "include_ai": True,
                "tissue_id": "liver",
            },
        },
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]

    with patch(
        "hss_api.services.copilot.run_scientific_critic",
        side_effect=RuntimeError("mock AI boom"),
    ):
        started = client.post(
            f"/projects/{project_id}/runs/{run_id}/start", headers=headers
        )
    assert started.status_code == 200, started.text
    run = started.json()
    assert run["expression_payload"] is not None
    assert run["status"] == "partial"
    assert any("AI interpretation failed" in str(w) for w in run["warnings"])


def test_org_isolation_on_start(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers_a = _auth("scientist@example.com", org_ids["org_a"])
    headers_b = _auth("outsider@example.com", org_ids["org_b"])
    project_id = _create_project(client, headers_a)
    version_id = _upload_dataset(client, headers_a, project_id)
    created = client.post(
        f"/projects/{project_id}/runs",
        headers=headers_a,
        json={
            "run_mode": "REAL_ANALYSIS",
            "dataset_version_ids": [version_id],
            "analysis_configuration": {
                "treatment_group": "treated",
                "comparator_group": "control",
                "confirmed": True,
            },
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    assert (
        client.post(
            f"/projects/{project_id}/runs/{run_id}/start", headers=headers_b
        ).status_code
        == 404
    )


def test_stage_transitions_and_cancel(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    version_id = _upload_dataset(client, headers, project_id)
    created = client.post(
        f"/projects/{project_id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "dataset_version_ids": [version_id],
            "analysis_configuration": {
                "treatment_group": "treated",
                "comparator_group": "control",
                "confirmed": True,
            },
        },
    )
    run_id = created.json()["id"]
    canceled = client.post(
        f"/projects/{project_id}/runs/{run_id}/cancel", headers=headers
    )
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"
    assert canceled.json()["cancel_requested"] is True


def test_legacy_cannot_start(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session: Session,
) -> None:
    headers = _auth("scientist@example.com", org_ids["org_a"])
    project_id = _create_project(client, headers)
    # Create fictional then manually mark legacy is hard via API; test repo path.
    from hss_api.models.project import Project

    project = session.get(Project, uuid.UUID(project_id))
    assert project is not None
    run = AnalysisRunRepository(session).create(
        project_id=project.id,
        organization_id=project.organization_id,
        created_by=project.created_by,
        candidate_ids=[],
        experiment_definition_id=None,
        dataset_version_ids=[],
        simulation_run_id=None,
        model_name=None,
        model_version=None,
        pipeline_version="hss-pipeline-v1",
        run_mode=AnalysisRunMode.FICTIONAL_DEMO.value,
        outcome="pending",
    )
    run.run_mode = AnalysisRunMode.LEGACY_UNCLASSIFIED.value
    session.commit()
    resp = client.post(
        f"/projects/{project_id}/runs/{run.id}/start", headers=headers
    )
    assert resp.status_code == 422
    assert "LEGACY" in resp.text
