"""Project API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from hss_api.models.enums import DevelopmentStage, ProjectStatus


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    indication: str | None = Field(default=None, max_length=255)
    development_stage: DevelopmentStage = DevelopmentStage.DISCOVERY


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    indication: str | None = Field(default=None, max_length=255)
    development_stage: DevelopmentStage | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: str | None
    indication: str | None
    development_stage: DevelopmentStage
    status: ProjectStatus
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    version: int


class ProjectListResponse(BaseModel):
    items: list[ProjectRead]
