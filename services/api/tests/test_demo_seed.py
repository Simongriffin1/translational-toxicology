"""Demo seed unit tests (Phase 12)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.config import Settings, clear_settings_cache
from hss_api.db.demo_seed import (
    DEMO_MARKER,
    DEMO_PROJECT_ID,
    reset_demo,
    seed_demo,
)
from hss_api.models import EvidenceRecord, Project
from hss_api.repositories.candidates import CandidateRepository
from hss_api.repositories.experiments import ExperimentRepository


def test_demo_seed_refuses_production_flag() -> None:
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DEV_AUTH_ENABLED="false",
            STORAGE_BACKEND="s3",
            STORAGE_S3_BUCKET="b",
            DATABASE_URL="postgresql+psycopg://hss:hss@db/hss",
            TRANSCRIPTOMIC_INLINE_EXECUTE="false",
            DEMO_SEED_ENABLED="true",
            LOG_LEVEL="INFO",
        )


def test_demo_seed_and_reset(session: Session, app_env: None) -> None:
    clear_settings_cache()
    settings = Settings(APP_ENV="test", DEMO_SEED_ENABLED="true")
    result = seed_demo(session, settings, replace=True)
    assert result.project_id == DEMO_PROJECT_ID

    cands = CandidateRepository(session).list_for_project(DEMO_PROJECT_ID)
    assert len(cands) == 2
    names = {c.name for c in cands}
    assert "Candidate A (FICTIONAL)" in names
    assert "Candidate B (FICTIONAL)" in names

    for c in cands:
        loaded = CandidateRepository(session).get_in_project(c.id, DEMO_PROJECT_ID)
        assert loaded is not None
        assert loaded.candidate_targets
        assert loaded.candidate_off_targets

    exps = ExperimentRepository(session).list_for_project(DEMO_PROJECT_ID)
    assert len(exps) == 9  # 3 doses × 3 timepoints

    evidence = list(
        session.scalars(
            select(EvidenceRecord).where(EvidenceRecord.project_id == DEMO_PROJECT_ID)
        ).all()
    )
    natures = {e.claim_nature for e in evidence}
    assert "observed" in natures
    assert "generated" in natures
    assert any(DEMO_MARKER in (e.title or "") or DEMO_MARKER in (e.summary or "") for e in evidence)
    assert any("CONFLICTING" in e.title for e in evidence)

    deleted = reset_demo(session, settings)
    assert deleted >= 1
    assert session.get(Project, DEMO_PROJECT_ID) is None
