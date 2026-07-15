"""API test fixtures using SQLite files (UUID-compatible)."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from hss_api.config import clear_settings_cache
from hss_api.db.base import Base
from hss_api.db.session import create_db_engine, get_db, reset_engine_state
from hss_api.main import create_app
from hss_api.models import (  # noqa: F401 — register metadata
    AnalysisRun,
    AnalysisRunStage,
    AuditEvent,
    BiologicMetadata,
    Candidate,
    CandidateOffTarget,
    CandidateTarget,
    CellType,
    CompoundMetadata,
    DataQualityIssue,
    Dataset,
    DatasetFile,
    DatasetVersion,
    DataTransformation,
    DoseDefinition,
    EvidenceRecord,
    ExperimentDefinition,
    ExposureDefinition,
    ExpressionArtifact,
    ExternalIdentity,
    FileArtifact,
    Indication,
    Job,
    ModelInputArtifact,
    ModelOutputArtifact,
    ModelProvider,
    ModelVersion,
    OffTarget,
    OidcLoginChallenge,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    Perturbation,
    Project,
    ProviderJob,
    Sample,
    SampleMetadata,
    SimulationRequest,
    SimulationRun,
    Species,
    Target,
    Tissue,
    User,
    UserSession,
)
from hss_api.models.enums import OrganizationRole


@pytest.fixture()
def db_url(tmp_path: Path) -> str:
    return f"sqlite+pysqlite:///{tmp_path / 'test.db'}"


@pytest.fixture()
def app_env(
    monkeypatch: pytest.MonkeyPatch, db_url: str, tmp_path: Path
) -> Generator[None, None, None]:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("DEV_AUTH_DEFAULT_USER_EMAIL", "scientist@example.com")
    monkeypatch.setenv("AUTH_MODE", "DEVELOPMENT")
    monkeypatch.setenv("WEB_ORIGIN", "http://localhost:3000")
    monkeypatch.setenv("APP_VERSION", "0.1.0-test")
    monkeypatch.setenv("GIT_SHA", "testsha")
    monkeypatch.setenv("STORAGE_BACKEND", "filesystem")
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path / "storage"))
    clear_settings_cache()
    reset_engine_state()
    from hss_api.storage import clear_object_storage_cache
    from hss_api.services.copilot import clear_llm_provider_cache
    from hss_api.observability.shutdown import reset_shutdown_gate

    clear_object_storage_cache()
    clear_llm_provider_cache()
    reset_shutdown_gate()
    yield
    clear_settings_cache()
    reset_engine_state()
    clear_object_storage_cache()
    clear_llm_provider_cache()
    reset_shutdown_gate()


@pytest.fixture()
def engine(app_env: None, db_url: str) -> Generator[Engine, None, None]:
    engine = create_db_engine(db_url)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@pytest.fixture()
def session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    db = session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@pytest.fixture()
def seed_orgs(session: Session) -> dict[str, uuid.UUID]:
    org_a = Organization(id=uuid.uuid4(), name="Org A")
    org_b = Organization(id=uuid.uuid4(), name="Org B")
    scientist = User(
        id=uuid.uuid4(),
        email="scientist@example.com",
        display_name="Dev Scientist",
    )
    reviewer = User(
        id=uuid.uuid4(),
        email="reviewer@example.com",
        display_name="Dev Reviewer",
    )
    outsider = User(
        id=uuid.uuid4(),
        email="outsider@example.com",
        display_name="Org B User",
    )
    session.add_all([org_a, org_b, scientist, reviewer, outsider])
    session.flush()
    session.add_all(
        [
            OrganizationMembership(
                organization_id=org_a.id,
                user_id=scientist.id,
                role=OrganizationRole.SCIENTIST.value,
            ),
            OrganizationMembership(
                organization_id=org_a.id,
                user_id=reviewer.id,
                role=OrganizationRole.REVIEWER.value,
            ),
            OrganizationMembership(
                organization_id=org_b.id,
                user_id=outsider.id,
                role=OrganizationRole.SCIENTIST.value,
            ),
        ]
    )
    session.commit()
    return {
        "org_a": org_a.id,
        "org_b": org_b.id,
        "scientist": scientist.id,
        "reviewer": reviewer.id,
        "outsider": outsider.id,
    }


@pytest.fixture()
def client(
    app_env: None,
    engine: Engine,
    session_factory: sessionmaker[Session],
    seed_orgs: dict[str, uuid.UUID],
) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    from hss_api.db import session as session_module

    session_module._engine = engine
    session_module._SessionLocal = session_factory

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def org_ids(seed_orgs: dict[str, uuid.UUID]) -> dict[str, uuid.UUID]:
    return seed_orgs


def auth_headers(*, email: str, organization_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer dev:{email}",
        "X-Organization-Id": str(organization_id),
    }
