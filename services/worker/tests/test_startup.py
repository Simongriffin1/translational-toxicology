from __future__ import annotations

from pathlib import Path

import pytest

from hss_api.config import clear_settings_cache
from hss_api.db.base import Base
from hss_api.db.session import create_db_engine, reset_engine_state
from hss_api.models import Job  # noqa: F401 — register metadata
from hss_worker.main import run_startup


@pytest.fixture()
def worker_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'worker.db'}"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    clear_settings_cache()
    reset_engine_state()
    engine = create_db_engine(db_url)
    Base.metadata.create_all(bind=engine)
    engine.dispose()


def test_worker_startup_ok(worker_env: None) -> None:
    assert run_startup(once=True, process_jobs=True) == 0


def test_worker_startup_fails_without_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:////nonexistent/path/nope.db")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    clear_settings_cache()
    reset_engine_state()
    # Directory does not exist → operational error on connect
    assert run_startup(once=True, process_jobs=False) == 1
