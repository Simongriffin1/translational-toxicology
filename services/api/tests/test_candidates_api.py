from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from hss_api.models import AuditEvent


def auth_headers(*, email: str, organization_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(organization_id),
    }


def _create_project(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/projects",
        headers=headers,
        json={"name": "Phase3 Project", "development_stage": "discovery"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_candidate_lifecycle_targets_and_audit(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session_factory: sessionmaker[Session],
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers)

    created = client.post(
        f"/projects/{project_id}/candidates",
        headers={**headers, "X-Request-ID": "cand-req-1"},
        json={
            "name": "Candidate A",
            "internal_identifier": "CAND-A",
            "modality": "small_molecule",
            "development_stage": "preclinical",
            "mechanism_summary": "JAK1 inhibitor",
            "intended_indication": {
                "original_user_text": "autoimmune disease",
                "mapping_status": "unresolved",
            },
            "compound_metadata": {"smiles": "CCO", "chembl_id": "CHEMBL1"},
            "evidence_status": "draft",
        },
    )
    assert created.status_code == 201
    candidate = created.json()
    candidate_id = candidate["id"]
    assert candidate["modality"] == "small_molecule"
    assert candidate["compound_metadata"]["smiles"] == "CCO"

    target = client.post(
        f"/projects/{project_id}/candidates/{candidate_id}/targets",
        headers=headers,
        json={
            "identifier": "JAK1",
            "identifier_source": "hgnc",
            "mechanism": "inhibitor",
            "confidence": 0.9,
            "observation_status": "observed",
            "evidence_ids": ["ev-1"],
        },
    )
    assert target.status_code == 201
    assert target.json()["unrecognized_identifier"] is False

    unknown = client.post(
        f"/projects/{project_id}/candidates/{candidate_id}/targets",
        headers=headers,
        json={
            "identifier": "NOTAREALGENE",
            "identifier_source": "hgnc",
            "mechanism": "other",
        },
    )
    assert unknown.status_code == 201
    assert unknown.json()["unrecognized_identifier"] is True

    off = client.post(
        f"/projects/{project_id}/candidates/{candidate_id}/off-targets",
        headers=headers,
        json={
            "identifier": "CYP3A4",
            "identifier_source": "hgnc",
            "mechanism": "inhibitor",
            "relationship_type": "suspected",
        },
    )
    assert off.status_code == 201
    assert off.json()["unrecognized_identifier"] is False

    got = client.get(f"/projects/{project_id}/candidates/{candidate_id}", headers=headers)
    assert got.status_code == 200
    body = got.json()
    assert len(body["intended_targets"]) == 2
    assert len(body["known_off_targets"]) == 1

    patched = client.patch(
        f"/projects/{project_id}/candidates/{candidate_id}",
        headers=headers,
        json={"notes": "Updated notes", "evidence_status": "partial"},
    )
    assert patched.status_code == 200
    assert patched.json()["notes"] == "Updated notes"

    session = session_factory()
    try:
        events = list(session.scalars(select(AuditEvent)).all())
        actions = {e.action for e in events}
        assert "candidate.create" in actions
        assert "candidate.assign_target" in actions
        assert "candidate.assign_off_target" in actions
        assert "candidate.update" in actions
    finally:
        session.close()


def test_candidate_org_isolation(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers_a = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers_a)
    created = client.post(
        f"/projects/{project_id}/candidates",
        headers=headers_a,
        json={"name": "Private", "modality": "antibody"},
    )
    assert created.status_code == 201
    candidate_id = created.json()["id"]

    headers_b = auth_headers(email="outsider@example.com", organization_id=org_ids["org_b"])
    response = client.get(
        f"/projects/{project_id}/candidates/{candidate_id}",
        headers=headers_b,
    )
    assert response.status_code == 404


def test_experiment_definition_create_and_reject(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session_factory: sessionmaker[Session],
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, headers)
    cand = client.post(
        f"/projects/{project_id}/candidates",
        headers=headers,
        json={"name": "Cand B", "modality": "small_molecule"},
    )
    candidate_id = cand.json()["id"]

    rejected = client.post(
        f"/projects/{project_id}/experiment-definitions",
        headers=headers,
        json={
            "name": "Missing comparator",
            "candidate_id": candidate_id,
            "assay": "bulk_rna_seq",
            "sequencing_type": "illumina",
            "time_point_hours": 24,
            "dose": {"amount": 1.0, "unit": "uM"},
        },
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["rejected"] is True

    created = client.post(
        f"/projects/{project_id}/experiment-definitions",
        headers={**headers, "X-Request-ID": "exp-req-1"},
        json={
            "name": "Liver bulk RNA-seq",
            "candidate_id": candidate_id,
            "organism": "human",
            "species": {
                "original_user_text": "human",
                "canonical_value": "homo sapiens",
                "source_ontology": "NCBITaxon",
                "ontology_id": "9606",
                "mapping_status": "mapped",
                "reviewer_approval_status": "approved",
                "mapping_confidence": 0.99,
            },
            "tissue": {
                "original_user_text": "liver",
                "mapping_status": "unresolved",
            },
            "comparator": "vehicle",
            "assay": "bulk_rna_seq",
            "sequencing_type": "illumina",
            "time_point_hours": 24,
            "duration_hours": 24,
            "sample_count": 6,
            "dose": {"amount": 10.0, "unit": "uM"},
            "exposure": {"route": "in_vitro", "duration_hours": 24},
            "perturbation": {
                "name": "Candidate B",
                "perturbation_type": "compound",
            },
            "metadata_provenance": {"source": "manual_entry"},
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["rejected"] is False
    assert body["experiment"]["comparator"] == "vehicle"
    assert not any(i["code"] == "species_mapping_unresolved" for i in body["validation_issues"])

    unresolved = client.get(
        f"/projects/{project_id}/ontology-mappings/unresolved",
        headers=headers,
    )
    assert unresolved.status_code == 200
    assert len(unresolved.json()["items"]) >= 1

    session = session_factory()
    try:
        events = list(session.scalars(select(AuditEvent)).all())
        actions = {e.action for e in events}
        assert "experiment_definition.create" in actions
        assert "experiment_definition.reject" in actions
    finally:
        session.close()


def test_reviewer_cannot_write_candidate(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    scientist = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    project_id = _create_project(client, scientist)
    reviewer = auth_headers(email="reviewer@example.com", organization_id=org_ids["org_a"])
    response = client.post(
        f"/projects/{project_id}/candidates",
        headers=reviewer,
        json={"name": "Nope", "modality": "other"},
    )
    assert response.status_code == 403
