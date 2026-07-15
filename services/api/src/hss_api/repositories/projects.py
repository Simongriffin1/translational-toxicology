"""Project persistence."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.models import Project
from hss_api.models.enums import ProjectStatus
from hss_api.schemas.project import ProjectCreate, ProjectUpdate


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_organization(
        self,
        organization_id: uuid.UUID,
        *,
        include_archived: bool = False,
    ) -> list[Project]:
        stmt = select(Project).where(Project.organization_id == organization_id)
        if not include_archived:
            stmt = stmt.where(Project.status == ProjectStatus.ACTIVE.value)
        stmt = stmt.order_by(Project.created_at.desc())
        return list(self._session.scalars(stmt).all())

    def get_in_organization(
        self,
        project_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> Project | None:
        return self._session.scalar(
            select(Project).where(
                Project.id == project_id,
                Project.organization_id == organization_id,
            )
        )

    def create(
        self,
        *,
        organization_id: uuid.UUID,
        created_by: uuid.UUID,
        data: ProjectCreate,
    ) -> Project:
        project = Project(
            organization_id=organization_id,
            name=data.name,
            description=data.description,
            indication=data.indication,
            development_stage=data.development_stage.value,
            status=ProjectStatus.ACTIVE.value,
            created_by=created_by,
            version=1,
        )
        self._session.add(project)
        self._session.flush()
        return project

    def update(self, project: Project, data: ProjectUpdate) -> Project:
        if data.name is not None:
            project.name = data.name
        if data.description is not None:
            project.description = data.description
        if data.indication is not None:
            project.indication = data.indication
        if data.development_stage is not None:
            project.development_stage = data.development_stage.value
        project.version += 1
        self._session.flush()
        return project

    def archive(self, project: Project) -> Project:
        project.status = ProjectStatus.ARCHIVED.value
        project.archived_at = datetime.now(UTC)
        project.version += 1
        self._session.flush()
        return project
