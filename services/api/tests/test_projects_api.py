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


def test_project_lifecycle_and_audit(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
    session_factory: sessionmaker[Session],
) -> None:
    headers = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    create = client.post(
        "/projects",
        headers={**headers, "X-Request-ID": "audit-req-1"},
        json={
            "name": "Liver panel",
            "description": "Research project",
            "indication": "DILI risk research",
            "development_stage": "preclinical",
        },
    )
    assert create.status_code == 201
    project = create.json()
    project_id = project["id"]
    assert project["organization_id"] == str(org_ids["org_a"])
    assert project["version"] == 1

    listed = client.get("/projects", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    got = client.get(f"/projects/{project_id}", headers=headers)
    assert got.status_code == 200
    assert got.json()["name"] == "Liver panel"

    patched = client.patch(
        f"/projects/{project_id}",
        headers=headers,
        json={"name": "Liver panel v2"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Liver panel v2"
    assert patched.json()["version"] == 2

    archived = client.post(f"/projects/{project_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    session = session_factory()
    try:
        events = list(session.scalars(select(AuditEvent).order_by(AuditEvent.created_at)).all())
        actions = [e.action for e in events]
        assert "project.create" in actions
        assert "project.update" in actions
        assert "project.archive" in actions
        create_event = next(e for e in events if e.action == "project.create")
        assert create_event.request_id == "audit-req-1"
        assert create_event.actor_user_id == org_ids["scientist"]
        assert create_event.organization_id == org_ids["org_a"]
    finally:
        session.close()


def test_org_isolation_returns_404(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers_a = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    created = client.post(
        "/projects",
        headers=headers_a,
        json={"name": "Private A", "development_stage": "discovery"},
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    headers_b = auth_headers(email="outsider@example.com", organization_id=org_ids["org_b"])
    response = client.get(f"/projects/{project_id}", headers=headers_b)
    assert response.status_code == 404

    listed_b = client.get("/projects", headers=headers_b)
    assert listed_b.status_code == 200
    assert listed_b.json()["items"] == []


def test_reviewer_cannot_create(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    headers = auth_headers(email="reviewer@example.com", organization_id=org_ids["org_a"])
    response = client.post(
        "/projects",
        headers=headers,
        json={"name": "Nope", "development_stage": "discovery"},
    )
    assert response.status_code == 403


def test_reviewer_can_read(
    client: TestClient,
    org_ids: dict[str, uuid.UUID],
) -> None:
    scientist = auth_headers(email="scientist@example.com", organization_id=org_ids["org_a"])
    created = client.post(
        "/projects",
        headers=scientist,
        json={"name": "Readable", "development_stage": "discovery"},
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    reviewer = auth_headers(email="reviewer@example.com", organization_id=org_ids["org_a"])
    response = client.get(f"/projects/{project_id}", headers=reviewer)
    assert response.status_code == 200
