from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from hss_api.models.enums import DevelopmentStage
from hss_api.repositories.audit import AuditRepository, sanitize_metadata
from hss_api.repositories.projects import ProjectRepository
from hss_api.schemas.project import ProjectCreate, ProjectUpdate


def test_project_repository_crud(session: Session, seed_orgs: dict[str, uuid.UUID]) -> None:
    repo = ProjectRepository(session)
    created = repo.create(
        organization_id=seed_orgs["org_a"],
        created_by=seed_orgs["scientist"],
        data=ProjectCreate(
            name="Alpha",
            description="desc",
            indication="NASH",
            development_stage=DevelopmentStage.PRECLINICAL,
        ),
    )
    assert created.id is not None
    assert created.version == 1

    listed = repo.list_for_organization(seed_orgs["org_a"])
    assert len(listed) == 1

    fetched = repo.get_in_organization(created.id, seed_orgs["org_a"])
    assert fetched is not None
    assert fetched.name == "Alpha"

    # Org isolation at repository layer
    assert repo.get_in_organization(created.id, seed_orgs["org_b"]) is None

    updated = repo.update(fetched, ProjectUpdate(name="Alpha 2"))
    assert updated.name == "Alpha 2"
    assert updated.version == 2

    archived = repo.archive(updated)
    assert archived.status == "archived"
    assert archived.archived_at is not None
    assert repo.list_for_organization(seed_orgs["org_a"]) == []
    assert len(repo.list_for_organization(seed_orgs["org_a"], include_archived=True)) == 1


def test_audit_sanitize_strips_secrets() -> None:
    cleaned = sanitize_metadata(
        {
            "name": "ok",
            "password": "nope",
            "api_key": "nope",
            "nested_token_value": "nope",
        }
    )
    assert cleaned == {"name": "ok"}


def test_audit_repository_record(session: Session, seed_orgs: dict[str, uuid.UUID]) -> None:
    event = AuditRepository(session).record(
        actor_user_id=seed_orgs["scientist"],
        organization_id=seed_orgs["org_a"],
        action="project.create",
        target_type="project",
        target_id=str(uuid.uuid4()),
        request_id="req-1",
        metadata={"name": "P", "secret": "should-drop"},
    )
    assert event.metadata_json == {"name": "P"}
    assert event.request_id == "req-1"
