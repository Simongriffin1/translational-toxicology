"""API tests for analysis endpoints (Phases 6–9 wiring)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hss_api.models import AuditEvent, Organization, OrganizationMembership, Project, User
from hss_api.models.enums import OrganizationRole, ProjectStatus


def _create_org_project(
    session: Session, *, email: str, org_name: str
) -> tuple[User, Organization, Project]:
    email_norm = email.lower()
    user = User(email=email_norm, display_name=email_norm)
    org = Organization(name=org_name)
    session.add_all([user, org])
    session.flush()
    membership = OrganizationMembership(
        user_id=user.id,
        organization_id=org.id,
        role=OrganizationRole.SCIENTIST.value,
    )
    project = Project(
        organization_id=org.id,
        name=f"{org_name}-project",
        description="test",
        indication="liver",
        development_stage="discovery",
        status=ProjectStatus.ACTIVE.value,
        created_by=user.id,
        version=1,
    )
    session.add_all([membership, project])
    session.commit()
    return user, org, project


def _auth_headers(email: str, org_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(org_id),
    }


def test_bulk_rna_and_org_isolation(
    client: TestClient, session: Session
) -> None:
    user_a, org_a, project_a = _create_org_project(
        session, email="a-analyst@example.com", org_name="OrgA-Analysis"
    )
    _user_b, org_b, project_b = _create_org_project(
        session, email="b-analyst@example.com", org_name="OrgB-Analysis"
    )

    payload = {
        "design": "observed_only",
        "matrix_kind": "raw_counts",
        "gene_ids": ["G1", "G2", "G3"],
        "samples": [
            {"sample_id": "c1", "group": "control", "evidence_kind": "observed"},
            {"sample_id": "c2", "group": "control", "evidence_kind": "observed"},
            {"sample_id": "t1", "group": "treated", "evidence_kind": "observed"},
            {"sample_id": "t2", "group": "treated", "evidence_kind": "observed"},
        ],
        "counts": [
            [100.0, 110.0, 400.0, 420.0],
            [200.0, 190.0, 210.0, 205.0],
            [50.0, 55.0, 60.0, 58.0],
        ],
    }
    ok = client.post(
        f"/projects/{project_a.id}/analyses/bulk-rna",
        headers=_auth_headers(user_a.email, org_a.id),
        json=payload,
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["analysis_kind"] == "bulk_rna"
    assert "clinical toxicity" not in body["claim_boundary"].lower() or "not" in body[
        "claim_boundary"
    ].lower()
    assert "Not a clinical toxicity probability" in body["claim_boundary"]

    denied = client.post(
        f"/projects/{project_b.id}/analyses/bulk-rna",
        headers=_auth_headers(user_a.email, org_a.id),
        json=payload,
    )
    assert denied.status_code == 404

    events = session.query(AuditEvent).filter_by(action="analysis.bulk_rna.run").all()
    assert len(events) >= 1


def test_prioritization_and_recommendations(client: TestClient, session: Session) -> None:
    user, org, project = _create_org_project(
        session, email="prio@example.com", org_name="OrgPrio"
    )
    headers = _auth_headers(user.email, org.id)

    prio = client.post(
        f"/projects/{project.id}/analyses/prioritization",
        headers=headers,
        json={
            "tissue_id": "liver",
            "pathway_id": "PW1",
            "components": {
                "perturbation_magnitude": 0.8,
                "replicate_consistency": 0.7,
                "uncertainty_penalty": 0.2,
                "generated_only_penalty": 0.0,
            },
            "evidence_kinds": ["observed"],
            "ood_status": "none",
            "minimum_evidence_met": True,
        },
    )
    assert prio.status_code == 200, prio.text
    prio_body = prio.json()["result"]
    assert "claim_boundary" in prio.json() or "claim_boundary" in prio_body
    interpretation = str(prio_body.get("interpretation", "")).lower()
    assert "safe" not in interpretation or "not" in interpretation
    assert prio_body.get("config_version")

    rec = client.post(
        f"/projects/{project.id}/analyses/recommendations",
        headers=headers,
        json={
            "context": {
                "dose_response_uncertain": True,
                "generated_only_evidence": True,
                "transcriptomic_only": True,
            }
        },
    )
    assert rec.status_code == 200, rec.text
    ranked = rec.json()["result"].get("ranked", [])
    assert isinstance(ranked, list)


def test_pathway_ora_caveat(client: TestClient, session: Session) -> None:
    user, org, project = _create_org_project(
        session, email="path@example.com", org_name="OrgPath"
    )
    resp = client.post(
        f"/projects/{project.id}/analyses/pathways/ora",
        headers=_auth_headers(user.email, org.id),
        json={
            "foreground": ["GENE_A", "GENE_B"],
            "universe": ["GENE_A", "GENE_B", "GENE_C", "GENE_D"],
            "filter_description": "top genes by effect size",
        },
    )
    assert resp.status_code == 200, resp.text
    assert "not proof of toxicity" in resp.json()["result"]["scientific_restriction"].lower()
