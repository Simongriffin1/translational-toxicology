"""API tests for /projects/{id}/copilot/* endpoints."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hss_api.models import AuditEvent, Organization, OrganizationMembership, Project, User
from hss_api.models.enums import OrganizationRole, ProjectStatus
from hss_api.services.copilot import clear_llm_provider_cache


def _create_org_project(
    session: Session,
    *,
    email: str,
    org_name: str,
    role: OrganizationRole = OrganizationRole.SCIENTIST,
) -> tuple[User, Organization, Project]:
    email_norm = email.lower()
    user = User(email=email_norm, display_name=email_norm)
    org = Organization(name=org_name)
    session.add_all([user, org])
    session.flush()
    membership = OrganizationMembership(
        user_id=user.id,
        organization_id=org.id,
        role=role.value,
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


def test_copilot_disabled_by_default(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("LLM_MODE", "disabled")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user, org, project = _create_org_project(
        session, email="copilot-off@example.com", org_name="OrgCopilotOff"
    )
    resp = client.post(
        f"/projects/{project.id}/copilot/protocol-parser",
        headers=_auth_headers(user.email, org.id),
        json={"description": "liver RNA-seq experiment", "artifact_ids": []},
    )
    assert resp.status_code == 503
    assert "disabled" in resp.json()["detail"].lower()


def test_copilot_mock_protocol_and_audit(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("LLM_MOCK_SEED", "1")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user, org, project = _create_org_project(
        session, email="copilot-on@example.com", org_name="OrgCopilotOn"
    )
    resp = client.post(
        f"/projects/{project.id}/copilot/protocol-parser",
        headers=_auth_headers(user.email, org.id),
        json={
            "description": "Human liver bulk RNA-seq after compound treatment",
            "artifact_ids": ["art-protocol-1"],
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["agent"] == "protocol_parser"
    assert body["llm_mode"] == "mock"
    assert "clinical safety" in body["claim_boundary"].lower() or "does not" in body[
        "claim_boundary"
    ].lower()
    gen = body["payload"]["generation"]
    assert gen["model"]["mode_label"] == "mock"
    assert "MOCK" in (gen.get("warning") or "")

    audits = session.query(AuditEvent).filter(AuditEvent.action == "copilot.protocol_parser.run").all()
    assert len(audits) >= 1


def test_copilot_org_isolation(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user_a, org_a, _project_a = _create_org_project(
        session, email="a-copilot@example.com", org_name="OrgA-Copilot"
    )
    _user_b, _org_b, project_b = _create_org_project(
        session, email="b-copilot@example.com", org_name="OrgB-Copilot"
    )
    resp = client.post(
        f"/projects/{project_b.id}/copilot/protocol-parser",
        headers=_auth_headers(user_a.email, org_a.id),
        json={"description": "should not see", "artifact_ids": []},
    )
    assert resp.status_code == 404


def test_copilot_raw_matrix_rejected(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user, org, project = _create_org_project(
        session, email="copilot-matrix@example.com", org_name="OrgMatrix"
    )
    matrix_lines = ["\t".join(str(i * 10 + j) for j in range(10)) for i in range(5)]
    resp = client.post(
        f"/projects/{project.id}/copilot/protocol-parser",
        headers=_auth_headers(user.email, org.id),
        json={"description": "\n".join(matrix_lines), "artifact_ids": []},
    )
    assert resp.status_code == 422
    assert "matrix" in resp.json()["detail"].lower()


def test_copilot_critic_rejects_clinical_overclaim(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user, org, project = _create_org_project(
        session, email="copilot-critic@example.com", org_name="OrgCritic"
    )
    resp = client.post(
        f"/projects/{project.id}/copilot/scientific-critic",
        headers=_auth_headers(user.email, org.id),
        json={
            "claims": [
                {
                    "claim_id": "c1",
                    "statement": "This drug is clinically safe for humans",
                    "evidence_ids": ["e1"],
                    "claim_nature": "inferred",
                }
            ],
            "allowed_evidence_ids": ["e1"],
            "context": {},
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["payload"]["generation"]["data"]
    assert data["overall_verdict"] == "reject"
    assert "c1" not in data["approved_claim_ids"]


def test_copilot_read_only_forbidden(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODE", "mock")
    from hss_api.config import clear_settings_cache

    clear_settings_cache()
    clear_llm_provider_cache()

    user, org, project = _create_org_project(
        session,
        email="copilot-ro@example.com",
        org_name="OrgRO",
        role=OrganizationRole.READ_ONLY,
    )
    resp = client.post(
        f"/projects/{project.id}/copilot/protocol-parser",
        headers=_auth_headers(user.email, org.id),
        json={"description": "x", "artifact_ids": []},
    )
    assert resp.status_code == 403
