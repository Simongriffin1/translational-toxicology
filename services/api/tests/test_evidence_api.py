from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from hss_api.models import AuditEvent

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "adversarial"


def auth_headers(*, email: str, organization_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(organization_id),
    }


def _create_project(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/projects",
        headers=headers,
        json={"name": "Phase4 Project", "development_stage": "discovery"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_evidence_lifecycle_and_audit(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session_factory: sessionmaker[Session],
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers)

    created = client.post(
        f"/projects/{project_id}/evidence",
        headers={**headers, "X-Request-ID": "ev-req-1"},
        json={
            "evidence_type": "publication",
            "claim_nature": "observed",
            "title": "Example Tox Study",
            "summary": "Short note",
            "citation": "Doe et al. 2020",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["claim_nature"] == "observed"
    assert body["evidence_type"] == "publication"
    evidence_id = body["id"]

    listed = client.get(f"/projects/{project_id}/evidence", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    got = client.get(f"/projects/{project_id}/evidence/{evidence_id}", headers=headers)
    assert got.status_code == 200

    with session_factory() as session:
        events = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "evidence.create")
        ).all()
        assert len(events) >= 1
        assert events[-1].request_id == "ev-req-1"
        assert "raw_dataset" not in (events[-1].metadata_json or {})


def test_evidence_org_isolation(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers_a = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    headers_b = auth_headers(email="outsider@example.com", organization_id=org_ids["org_b"])
    project_id = _create_project(client, headers_a)
    created = client.post(
        f"/projects/{project_id}/evidence",
        headers=headers_a,
        json={
            "evidence_type": "user_note",
            "claim_nature": "user_supplied_claim",
            "title": "Private note",
        },
    )
    assert created.status_code == 201
    evidence_id = created.json()["id"]

    assert client.get(f"/projects/{project_id}/evidence", headers=headers_b).status_code == 404
    assert (
        client.get(f"/projects/{project_id}/evidence/{evidence_id}", headers=headers_b).status_code
        == 404
    )


def test_dataset_wizard_upload_validation_and_preview(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session_factory: sessionmaker[Session],
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers)

    wizard = client.post(
        f"/projects/{project_id}/datasets/wizard",
        headers={**headers, "X-Request-ID": "ds-req-1"},
        json={
            "name": "Fixture bulk",
            "claim_nature": "observed",
            "evidence_type": "public_dataset",
            "description": "Small CSV fixture",
        },
    )
    assert wizard.status_code == 201
    dataset_id = wizard.json()["dataset"]["id"]
    version_id = wizard.json()["version"]["id"]
    assert wizard.json()["dataset"]["claim_nature"] == "observed"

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
    payload = upload.json()
    assert payload["validation_status"] in {"passed", "passed_with_flags"}
    assert payload["content_hash"]

    validation = client.get(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/validation",
        headers=headers,
    )
    assert validation.status_code == 200
    val = validation.json()
    assert val["orientation_inferred"] is not None
    assert val["orientation_confidence"] is not None
    assert val["n_samples"] == 3

    problems = client.get(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/problems",
        headers=headers,
    )
    assert problems.status_code == 200

    samples = client.get(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/preview/samples",
        headers=headers,
    )
    assert samples.status_code == 200
    assert "S1" in samples.json()["items"]

    genes = client.get(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/preview/genes",
        headers=headers,
    )
    assert genes.status_code == 200
    assert "G1" in genes.json()["items"]

    provenance = client.get(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/provenance",
        headers=headers,
    )
    assert provenance.status_code == 200
    assert provenance.json()["claim_nature"] == "observed"
    assert len(provenance.json()["file_hashes"]) >= 1

    with session_factory() as session:
        events = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "dataset.upload_file")
        ).all()
        assert len(events) >= 1
        meta_json = events[-1].metadata_json or {}
        assert "raw_dataset" not in meta_json
        assert "content_hash" in meta_json


def test_dataset_org_isolation(client: TestClient, org_ids: dict[str, uuid.UUID]) -> None:
    headers_a = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    headers_b = auth_headers(email="outsider@example.com", organization_id=org_ids["org_b"])
    project_id = _create_project(client, headers_a)
    wizard = client.post(
        f"/projects/{project_id}/datasets/wizard",
        headers=headers_a,
        json={"name": "A only", "claim_nature": "generated", "evidence_type": "generated_dataset"},
    )
    assert wizard.status_code == 201
    dataset_id = wizard.json()["dataset"]["id"]
    version_id = wizard.json()["version"]["id"]

    assert client.get(f"/projects/{project_id}/datasets", headers=headers_b).status_code == 404
    assert (
        client.get(
            f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/validation",
            headers=headers_b,
        ).status_code
        == 404
    )


def test_reviewer_cannot_create_evidence(client: TestClient, org_ids: dict[str, uuid.UUID]) -> None:
    scientist = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    reviewer = auth_headers(email="reviewer@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, scientist)
    denied = client.post(
        f"/projects/{project_id}/evidence",
        headers=reviewer,
        json={
            "evidence_type": "user_note",
            "claim_nature": "user_supplied_claim",
            "title": "Nope",
        },
    )
    assert denied.status_code == 403


def test_adversarial_empty_upload_fails_validation(
    client: TestClient, org_ids: dict[str, uuid.UUID]
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers)
    wizard = client.post(
        f"/projects/{project_id}/datasets/wizard",
        headers=headers,
        json={"name": "bad", "claim_nature": "observed", "evidence_type": "internal_experiment"},
    )
    dataset_id = wizard.json()["dataset"]["id"]
    version_id = wizard.json()["version"]["id"]
    empty = (FIXTURES / "empty.csv").read_bytes()
    upload = client.post(
        f"/projects/{project_id}/datasets/{dataset_id}/versions/{version_id}/files",
        headers=headers,
        data={"file_kind": "bulk_expression"},
        files=[("file", ("empty.csv", BytesIO(empty), "text/csv"))],
    )
    assert upload.status_code == 201
    assert upload.json()["validation_status"] == "failed"
    assert any(i["code"] == "empty_file" for i in upload.json()["issues"])
