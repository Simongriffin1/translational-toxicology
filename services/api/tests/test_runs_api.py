"""API tests for Phase 11 AnalysisRun result workflow."""

from __future__ import annotations

import re
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.models import AuditEvent, Organization, OrganizationMembership, Project, User
from hss_api.models.analysis_run import AnalysisRun
from hss_api.models.enums import OrganizationRole, ProjectStatus
from hss_api.services.analysis_report import REPORT_SECTION_TITLES, generate_report_html


def _create_org_project(
    session: Session, *, email: str, org_name: str, role: OrganizationRole = OrganizationRole.SCIENTIST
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


def _auth(email: str, org_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(org_id),
    }


def test_create_succeeded_run_report_provenance_and_tables(
    client: TestClient, session: Session
) -> None:
    user, org, project = _create_org_project(
        session, email="run-sci@example.com", org_name="RunOrgA"
    )
    headers = _auth(user.email, org.id)
    create = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={
            "run_mode": "FICTIONAL_DEMO",
            "use_demo_fixture": True,
            "outcome": "succeeded",
            "include_generated": True,
            "candidate_ids": [],
            "model_name": "demo-model",
            "model_version": "1.0",
        },
    )
    assert create.status_code == 201, create.text
    body = create.json()
    run_id = body["id"]
    assert body["status"] == "succeeded"
    assert body["immutable"] is True
    assert body["evidence_composition"]["generated_n"] == 2
    assert "generated" in body["evidence_composition"]["labels"]
    assert body["expression_payload"] is not None
    assert any(
        g["claim_nature"] == "generated" for g in body["expression_payload"]["genes"]
    )

    report = client.get(f"/projects/{project.id}/runs/{run_id}/report", headers=headers)
    assert report.status_code == 200
    html = report.json()["html"]
    assert report.json()["section_count"] == 15
    assert report.json()["pdf_available"] is False
    for idx, title in enumerate(REPORT_SECTION_TITLES, start=1):
        assert f"{idx}. {title}" in html
    # Every claim paragraph should carry result:/evidence: refs
    assert "result:" in html
    assert "evidence:" in html
    assert "Generated profiles are labeled generated" in html
    assert "not a clinical toxicity probability" in html.lower() or "not a clinical" in html.lower()

    csv_resp = client.get(
        f"/projects/{project.id}/runs/{run_id}/tables/expression", headers=headers
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "gene_id" in csv_resp.text
    assert "claim_nature" in csv_resp.text
    assert "generated" in csv_resp.text

    section = client.get(
        f"/projects/{project.id}/runs/{run_id}/sections/safety", headers=headers
    )
    assert section.status_code == 200
    assert section.json()["empty"] is False
    assert "toxicity probability" not in section.json()["payload"]["interpretation"].lower()


def test_missing_evidence_partial_failed_empty_runs(
    client: TestClient, session: Session
) -> None:
    user, org, project = _create_org_project(
        session, email="run-partial@example.com", org_name="RunOrgPartial"
    )
    headers = _auth(user.email, org.id)

    partial = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={"outcome": "partial", "run_mode": "FICTIONAL_DEMO", "use_demo_fixture": True},
    ).json()
    assert partial["status"] == "partial"
    assert partial["recommendations_payload"] is None
    rec = client.get(
        f"/projects/{project.id}/runs/{partial['id']}/sections/recommendations",
        headers=headers,
    )
    assert rec.json()["empty"] is True

    failed = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={"outcome": "failed", "run_mode": "FICTIONAL_DEMO", "use_demo_fixture": False},
    ).json()
    assert failed["status"] == "failed"
    assert failed["qc_payload"] is None
    assert failed["error_message"]

    empty = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={"outcome": "empty", "run_mode": "FICTIONAL_DEMO"},
    ).json()
    assert empty["status"] == "succeeded"
    assert empty["expression_payload"] is None
    assert empty["available_sections"] == []

    # Regenerating report for empty still produces 15 sections with unavailable refs
    regen = client.post(
        f"/projects/{project.id}/runs/{empty['id']}/report", headers=headers
    )
    assert regen.status_code == 200
    assert "QC section not available" in regen.json()["html"]
    assert len(re.findall(r'id="section-\d+"', regen.json()["html"])) == 15


def test_rerun_immutability_and_org_isolation(
    client: TestClient, session: Session
) -> None:
    user_a, org_a, project_a = _create_org_project(
        session, email="iso-a@example.com", org_name="IsoA"
    )
    user_b, org_b, project_b = _create_org_project(
        session, email="iso-b@example.com", org_name="IsoB"
    )
    headers_a = _auth(user_a.email, org_a.id)
    headers_b = _auth(user_b.email, org_b.id)

    created = client.post(
        f"/projects/{project_a.id}/runs",
        headers=headers_a,
        json={"outcome": "succeeded", "include_generated": False, "run_mode": "FICTIONAL_DEMO", "use_demo_fixture": True},
    )
    assert created.status_code == 201
    run = created.json()
    assert run["evidence_composition"]["generated_n"] == 0

    # Cross-org list/get must 404
    assert (
        client.get(f"/projects/{project_a.id}/runs", headers=headers_b).status_code
        == 404
    )
    assert (
        client.get(
            f"/projects/{project_a.id}/runs/{run['id']}", headers=headers_b
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/projects/{project_b.id}/runs/{run['id']}", headers=headers_a
        ).status_code
        == 404
    )

    rerun = client.post(
        f"/projects/{project_a.id}/runs/{run['id']}/rerun",
        headers=headers_a,
        json={"outcome": "succeeded", "include_generated": True, "run_mode": "FICTIONAL_DEMO", "use_demo_fixture": True},
    )
    assert rerun.status_code == 201
    new_run = rerun.json()
    assert new_run["version"] == 2
    assert new_run["parent_run_id"] == run["id"]
    assert new_run["version_group_id"] == run["version_group_id"]
    assert new_run["id"] != run["id"]

    # Original remains unchanged (immutable)
    original = client.get(
        f"/projects/{project_a.id}/runs/{run['id']}", headers=headers_a
    ).json()
    assert original["evidence_composition"]["generated_n"] == 0
    assert original["immutable"] is True

    audits = (
        session.execute(
            select(AuditEvent)
            .where(AuditEvent.organization_id == org_a.id)
            .where(
                AuditEvent.action.in_(["analysis_run.create", "analysis_run.rerun"])
            )
        )
        .scalars()
        .all()
    )
    assert len(audits) >= 2


def test_read_only_cannot_create_run(client: TestClient, session: Session) -> None:
    user, org, project = _create_org_project(
        session,
        email="ro@example.com",
        org_name="ROOrg",
        role=OrganizationRole.READ_ONLY,
    )
    headers = _auth(user.email, org.id)
    resp = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={"outcome": "succeeded", "run_mode": "FICTIONAL_DEMO"},
    )
    assert resp.status_code == 403


def test_admin_audit_org_isolation(client: TestClient, session: Session) -> None:
    user_a, org_a, project_a = _create_org_project(
        session, email="admin-a@example.com", org_name="AdminA"
    )
    user_b, org_b, _project_b = _create_org_project(
        session, email="admin-b@example.com", org_name="AdminB"
    )
    headers_a = _auth(user_a.email, org_a.id)
    headers_b = _auth(user_b.email, org_b.id)

    run = client.post(
        f"/projects/{project_a.id}/runs",
        headers=headers_a,
        json={"outcome": "succeeded", "run_mode": "FICTIONAL_DEMO", "use_demo_fixture": True},
    ).json()

    audit_a = client.get("/admin/audit", headers=headers_a)
    assert audit_a.status_code == 200
    ids = {item["target_id"] for item in audit_a.json()["items"]}
    assert str(run["id"]) in ids

    audit_b = client.get("/admin/audit", headers=headers_b)
    assert audit_b.status_code == 200
    ids_b = {item["target_id"] for item in audit_b.json()["items"]}
    assert str(run["id"]) not in ids_b

    models = client.get("/admin/models", headers=headers_a)
    assert models.status_code == 200
    assert "items" in models.json()


def test_report_requires_evidence_refs_for_claims() -> None:
    run = AnalysisRun(
        id=uuid.uuid4(),
        project_id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        created_by=uuid.uuid4(),
        version_group_id=uuid.uuid4(),
        version=1,
        status="succeeded",
        immutable=True,
        candidate_ids=[],
        dataset_version_ids=[],
        evidence_composition={"observed_n": 0, "generated_n": 0, "inferred_n": 0},
        uncertainty_status="unknown",
        warnings=[],
        table_artifacts={},
        input_hashes=[],
        output_hashes=[],
        processing_steps=[],
        reproducibility={},
        pipeline_version="hss-pipeline-v1",
        run_mode="LEGACY_UNCLASSIFIED",
    )
    html = generate_report_html(run)
    # Missing sections still cite result IDs (unavailable), never bare unsourced claims
    assert "result:" in html
    assert "missing evidence" not in html.lower() or "unavailable" in html.lower()
    assert all(f'id="section-{i}"' in html for i in range(1, 16))


def test_non_fixture_succeeded_does_not_invent_demo_genes(
    client: TestClient, session: Session
) -> None:
    """REAL/non-demo creates must not apply build_demo_fixture payloads."""
    user, org, project = _create_org_project(
        session, email="b1-fix@example.com", org_name="B1Org"
    )
    headers = _auth(user.email, org.id)
    denied = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={
            "run_mode": "REAL_ANALYSIS",
            "use_demo_fixture": False,
            "outcome": "succeeded",
            "candidate_ids": [],
            "dataset_version_ids": [],
        },
    )
    assert denied.status_code == 422, denied.text
    assert (
        "dataset_version" in denied.text.lower()
        or "fictional" in denied.text.lower()
        or "real_analysis" in denied.text.lower()
    )

    ok = client.post(
        f"/projects/{project.id}/runs",
        headers=headers,
        json={"run_mode": "FICTIONAL_DEMO", "use_demo_fixture": True, "outcome": "succeeded"},
    )
    assert ok.status_code == 201, ok.text
    body = ok.json()
    assert body["run_mode"] == "FICTIONAL_DEMO"
    assert body["expression_payload"] is not None
    assert any(g["gene_id"] == "GENE_A" for g in body["expression_payload"]["genes"])
    assert any("FICTIONAL DEMO FIXTURE" in w for w in body["warnings"])
    assert body["reproducibility"].get("fictional_demo") is True
    assert body["reproducibility"].get("engines_executed_on_project_data") is False
    assert "differential_expression" not in body["processing_steps"]
    assert "demo_fixture_packaging" in body["processing_steps"]
