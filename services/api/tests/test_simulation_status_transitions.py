"""Status transition tests for simulation runs / provider jobs."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from hss_api.config import Settings, clear_settings_cache
from hss_api.models.enums import SimulationRunStatus
from hss_api.models.project import Project
from hss_api.services.transcriptomic import execute_simulation_run, submit_simulation


@pytest.fixture()
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_ENABLED", "true")
    monkeypatch.setenv("TRANSCRIPTOMIC_GENERATION_MODE", "mock")
    monkeypatch.setenv("TRANSCRIPTOMIC_INLINE_EXECUTE", "false")
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path / "storage"))
    clear_settings_cache()
    return Settings()


def test_queued_running_succeeded(
    session: Session,
    seed_orgs: dict[str, uuid.UUID],
    settings: Settings,
) -> None:
    project = Project(
        organization_id=seed_orgs["org_a"],
        name="Status project",
        created_by=seed_orgs["scientist"],
    )
    session.add(project)
    session.flush()

    run = submit_simulation(
        session,
        settings,
        project_id=project.id,
        organization_id=seed_orgs["org_a"],
        created_by=seed_orgs["scientist"],
        model_id="gem-1-bulk",
        kind="baseline",
        query={
            "sampling_strategy": "mean estimation",
            "inputs": [{"metadata": {"sex": "female"}, "num_samples": 1}],
            "seed": 2,
        },
        request_metadata={},
        expected_gene_order=None,
    )
    assert run.status == SimulationRunStatus.QUEUED.value
    assert run.provider_jobs[0].status == SimulationRunStatus.QUEUED.value

    finished = execute_simulation_run(session, settings, run.id)
    assert finished.status == SimulationRunStatus.SUCCEEDED.value
    assert finished.provider_jobs[0].status == SimulationRunStatus.SUCCEEDED.value
    assert finished.mode_label == "MOCK"


def test_failed_transition(
    session: Session,
    seed_orgs: dict[str, uuid.UUID],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = Project(
        organization_id=seed_orgs["org_a"],
        name="Fail project",
        created_by=seed_orgs["scientist"],
    )
    session.add(project)
    session.flush()

    run = submit_simulation(
        session,
        settings,
        project_id=project.id,
        organization_id=seed_orgs["org_a"],
        created_by=seed_orgs["scientist"],
        model_id="gem-1-bulk",
        kind="baseline",
        query={
            "sampling_strategy": "mean estimation",
            "inputs": [{"metadata": {"sex": "female"}, "num_samples": 1}],
            "seed": 2,
        },
        request_metadata={},
        expected_gene_order=None,
    )

    from hss_scientific.transcriptomic import mock as mock_mod

    original = mock_mod.MockTranscriptomicGenerationProvider.generate_baseline

    def boom(self, request):  # type: ignore[no-untyped-def]
        from hss_scientific.transcriptomic.errors import PermanentProviderError

        raise PermanentProviderError("forced failure")

    monkeypatch.setattr(mock_mod.MockTranscriptomicGenerationProvider, "generate_baseline", boom)
    with pytest.raises(Exception):
        execute_simulation_run(session, settings, run.id)
    session.refresh(run)
    assert run.status == SimulationRunStatus.FAILED.value
    monkeypatch.setattr(
        mock_mod.MockTranscriptomicGenerationProvider, "generate_baseline", original
    )


# silence unused import warning for sessionmaker in type checkers
_ = sessionmaker
