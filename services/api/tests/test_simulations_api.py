"""API tests for transcriptomic simulations."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hss_api.config import clear_settings_cache


def auth_headers(*, email: str, organization_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(organization_id),
    }


@pytest.fixture()
def mock_gen_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_ENABLED", "true")
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_MODE", "mock")
    monkeypatch.setenv("TRANSCRIPTOMIC_INLINE_EXECUTE", "true")
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path / "storage"))
    clear_settings_cache()


def _create_project(client: TestClient, org_ids: dict[str, uuid.UUID]) -> str:
    response = client.post(
        "/projects",
        headers=auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"]),
        json={"name": "Sim Project", "development_stage": "discovery"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_integration_status_reports_mode(
    client: TestClient, org_ids: dict[str, uuid.UUID], mock_gen_env: None
) -> None:
    response = client.get(
        "/integrations/transcriptomic",
        headers=auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"]),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["active_mode"] == "mock"
    assert body["integration_enabled"] is True
    assert body["official_api_key_env"] == "SYNTHESIZE_API_KEY"


def test_mock_baseline_simulation_succeeds(
    client: TestClient, org_ids: dict[str, uuid.UUID], mock_gen_env: None
) -> None:
    project_id = _create_project(client, org_ids)
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    models = client.get(f"/projects/{project_id}/simulations/models", headers=headers)
    assert models.status_code == 200
    assert models.json()["active_mode"] == "mock"
    assert any(m["model_id"] == "gem-1-bulk" for m in models.json()["items"])

    create = client.post(
        f"/projects/{project_id}/simulations",
        headers=headers,
        json={
            "model_id": "gem-1-bulk",
            "kind": "baseline",
            "query": {
                "sampling_strategy": "mean estimation",
                "inputs": [
                    {
                        "metadata": {
                            "sex": "female",
                            "sample_type": "primary tissue",
                            "tissue_ontology_id": "UBERON:0002107",
                        },
                        "num_samples": 1,
                    }
                ],
                "seed": 3,
                "deterministic_latents": True,
            },
            "request_metadata": {"note": "api-test"},
        },
    )
    assert create.status_code == 201, create.text
    run = create.json()
    assert run["status"] == "succeeded"
    assert run["mode_label"] == "MOCK"
    assert run["evidence_kind"] == "generated"
    assert "Generated" in run["generated_data_warning"]
    assert run["provider_jobs"][0]["status"] == "succeeded"
    assert run["expression_artifacts"]
    assert run["output_artifacts"]
    assert run["provenance"]["request_hash"]

    get = client.get(f"/projects/{project_id}/simulations/{run['id']}", headers=headers)
    assert get.status_code == 200
    artifact_id = run["output_artifacts"][0]["id"]
    download = client.get(
        f"/projects/{project_id}/simulations/{run['id']}/artifacts/{artifact_id}/download",
        headers=headers,
    )
    assert download.status_code == 200
    assert download.headers["x-evidence-kind"] == "generated"


def test_org_isolation_simulation(
    client: TestClient, org_ids: dict[str, uuid.UUID], mock_gen_env: None
) -> None:
    project_id = _create_project(client, org_ids)
    headers_a = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    create = client.post(
        f"/projects/{project_id}/simulations",
        headers=headers_a,
        json={
            "model_id": "gem-1-bulk",
            "kind": "baseline",
            "query": {
                "sampling_strategy": "mean estimation",
                "inputs": [{"metadata": {"sex": "male"}, "num_samples": 1}],
                "seed": 1,
            },
        },
    )
    assert create.status_code == 201
    run_id = create.json()["id"]
    headers_b = auth_headers(email="outsider@example.com", organization_id=org_ids["org_b"])
    denied = client.get(
        f"/projects/{project_id}/simulations/{run_id}",
        headers=headers_b,
    )
    assert denied.status_code == 404


def test_unsupported_request_rejected(
    client: TestClient, org_ids: dict[str, uuid.UUID], mock_gen_env: None
) -> None:
    project_id = _create_project(client, org_ids)
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    response = client.post(
        f"/projects/{project_id}/simulations",
        headers=headers,
        json={
            "model_id": "gem-1-bulk",
            "kind": "reference_conditioned",
            "query": {
                "sampling_strategy": "mean estimation",
                "inputs": [{"counts": [1, 2, 3], "num_samples": 1}],
            },
        },
    )
    assert response.status_code == 400


def test_disabled_by_default(client: TestClient, org_ids: dict[str, uuid.UUID]) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    status = client.get("/integrations/transcriptomic", headers=headers)
    assert status.status_code == 200
    assert status.json()["active_mode"] == "disabled"


def test_live_mode_settings_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_ENABLED", "true")
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_MODE", "live")
    monkeypatch.delenv("SYNTHESIZE_API_KEY", raising=False)
    monkeypatch.delenv("SYNTHBIO_API_KEY", raising=False)
    clear_settings_cache()
    from pydantic import ValidationError

    from hss_api.config import Settings

    with pytest.raises(ValidationError, match="SYNTHESIZE_API_KEY"):
        Settings()
