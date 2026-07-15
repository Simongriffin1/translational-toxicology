from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_alembic_upgrade_and_downgrade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "migrate.db"
    url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)

    api_root = Path(__file__).resolve().parents[1]
    cfg = Config(str(api_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_root / "alembic"))

    command.upgrade(cfg, "head")
    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "organizations",
            "organization_memberships",
            "projects",
            "audit_events",
            "jobs",
            "candidates",
            "targets",
            "off_targets",
            "candidate_targets",
            "candidate_off_targets",
            "compound_metadata",
            "biologic_metadata",
            "indications",
            "tissues",
            "cell_types",
            "species",
            "perturbations",
            "dose_definitions",
            "exposure_definitions",
            "experiment_definitions",
            "file_artifacts",
            "datasets",
            "evidence_records",
            "dataset_versions",
            "dataset_files",
            "samples",
            "sample_metadata",
            "data_transformations",
            "data_quality_issues",
            "analysis_runs",
            "analysis_run_stages",
            "external_identities",
            "user_sessions",
            "oidc_login_challenges",
            "organization_invitations",
            "alembic_version",
        }.issubset(tables)
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert version == "20260715_0007"
            cols = {c["name"] for c in inspect(engine).get_columns("analysis_runs")}
            assert {"run_mode", "analysis_configuration", "job_id", "cancel_requested"}.issubset(
                cols
            )
            user_cols = {c["name"] for c in inspect(engine).get_columns("users")}
            assert {"status", "email_verified_at"}.issubset(user_cols)
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert "users" not in tables
        assert "projects" not in tables
    finally:
        engine.dispose()
