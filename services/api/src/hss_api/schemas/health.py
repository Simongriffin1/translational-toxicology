"""Health and version response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LiveResponse(BaseModel):
    status: str = Field(examples=["ok"])


class ReadyResponse(BaseModel):
    status: str
    database: str


class VersionResponse(BaseModel):
    name: str
    version: str
    git_sha: str
    app_env: str
