"""OIDC authorization-code + PKCE integration tests with in-process fake IdP."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from hss_api.auth.fake_oidc import FakeOidcProvider
from hss_api.auth.invitations import InvitationService
from hss_api.auth.oidc_client import OidcClient, OidcDiscovery
from hss_api.config import clear_settings_cache, get_settings
from hss_api.db.base import Base
from hss_api.db.session import create_db_engine, reset_engine_state
from hss_api.models.enums import OrganizationRole
from hss_api.models.user import Organization, OrganizationMembership, User


@pytest.fixture()
def oidc_stack(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Generator[tuple[TestClient, Session, FakeOidcProvider], None, None]:
    db_path = tmp_path / "oidc.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    issuer = "http://testserver/fake-oidc"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("AUTH_MODE", "OIDC")
    monkeypatch.setenv("DEV_AUTH_ENABLED", "false")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("WEB_ORIGIN", "http://localhost:3000")
    monkeypatch.setenv("ALLOWED_REDIRECT_ORIGINS", "http://localhost:3000")
    monkeypatch.setenv("OIDC_ISSUER", issuer)
    monkeypatch.setenv("OIDC_CLIENT_ID", "hss-test")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "http://testserver/auth/oidc/callback")
    monkeypatch.setenv("OIDC_SCOPES", "openid profile email")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret-at-least-32-chars")
    monkeypatch.setenv("SECURE_COOKIES", "false")
    monkeypatch.setenv("CSRF_PROTECTION_READY", "true")
    monkeypatch.setenv("STORAGE_BACKEND", "filesystem")
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path / "storage"))
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.delenv("AUTH_PROVIDER", raising=False)

    clear_settings_cache()
    reset_engine_state()
    from hss_api.observability.shutdown import reset_shutdown_gate
    from hss_api.storage import clear_object_storage_cache

    clear_object_storage_cache()
    reset_shutdown_gate()

    assert get_settings().auth_mode == "OIDC"

    engine = create_db_engine(db_url)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = factory()

    fake = FakeOidcProvider(issuer=issuer, client_id="hss-test")
    doc = fake.discovery_document()

    def _discovery(self: OidcClient, *, force: bool = False) -> OidcDiscovery:
        del force
        return OidcDiscovery(
            issuer=str(doc["issuer"]).rstrip("/"),
            authorization_endpoint=str(doc["authorization_endpoint"]),
            token_endpoint=str(doc["token_endpoint"]),
            jwks_uri=str(doc["jwks_uri"]),
            end_session_endpoint=str(doc.get("end_session_endpoint") or "") or None,
            raw=doc,
        )

    def _exchange(self: OidcClient, *, code: str, code_verifier: str) -> dict[str, Any]:
        return fake.exchange(
            code=code,
            redirect_uri=self.redirect_uri,
            client_id=self.client_id,
            code_verifier=code_verifier,
            client_secret=self.client_secret,
        )

    def _jwks_client(self: OidcClient) -> Any:
        class _Key:
            def __init__(self, key: Any) -> None:
                self.key = key

        class _Client:
            def get_signing_key_from_jwt(self, token: str) -> _Key:
                import jwt

                header = jwt.get_unverified_header(token)
                kid = header.get("kid")
                idx = fake._kids.index(kid) if kid in fake._kids else -1
                return _Key(fake._private_keys[idx].public_key())

        return _Client()

    monkeypatch.setattr(OidcClient, "discovery", _discovery)
    monkeypatch.setattr(OidcClient, "exchange_code", _exchange)
    monkeypatch.setattr(OidcClient, "_jwks_client", _jwks_client)

    from hss_api.main import create_app

    app = create_app()
    # Mount authorize endpoint via TestClient hitting fake router included in app.
    client = TestClient(app, base_url="http://testserver")
    try:
        yield client, db, fake
    finally:
        db.close()
        engine.dispose()
        clear_settings_cache()
        reset_engine_state()


def _follow_login(
    client: TestClient,
    fake: FakeOidcProvider,
    *,
    return_to: str = "/projects",
) -> None:
    response = client.get(f"/auth/oidc/login?return_to={return_to}", follow_redirects=False)
    assert response.status_code == 302, response.text
    authorize_url = response.headers["location"]
    parsed = urlparse(authorize_url)
    params = parse_qs(parsed.query)
    redirect = fake.start_authorize(
        client_id=params["client_id"][0],
        redirect_uri=params["redirect_uri"][0],
        state=params["state"][0],
        nonce=params["nonce"][0],
        code_challenge=params["code_challenge"][0],
        code_challenge_method=params.get("code_challenge_method", ["S256"])[0],
    )
    final = client.get(redirect, follow_redirects=False)
    assert final.status_code == 302, final.headers
    assert client.cookies.get("hss_session"), final.headers.get("location")


def test_oidc_login_callback_sets_session(
    oidc_stack: tuple[TestClient, Session, FakeOidcProvider],
) -> None:
    client, _db, fake = oidc_stack
    _follow_login(client, fake)
    session = client.get("/auth/session")
    assert session.status_code == 200
    body = session.json()
    assert body["authenticated"] is True
    assert body["user"]["email"] == "alice@example.com"


def test_invalid_state_rejected(oidc_stack: tuple[TestClient, Session, FakeOidcProvider]) -> None:
    client, _db, _fake = oidc_stack
    response = client.get(
        "/auth/oidc/callback?code=x&state=not-a-real-state",
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "error=" in response.headers["location"]


def test_callback_replay_rejected(
    oidc_stack: tuple[TestClient, Session, FakeOidcProvider],
) -> None:
    client, _db, fake = oidc_stack
    response = client.get("/auth/oidc/login?return_to=/", follow_redirects=False)
    authorize_url = response.headers["location"]
    parsed = urlparse(authorize_url)
    params = parse_qs(parsed.query)
    redirect = fake.start_authorize(
        client_id=params["client_id"][0],
        redirect_uri=params["redirect_uri"][0],
        state=params["state"][0],
        nonce=params["nonce"][0],
        code_challenge=params["code_challenge"][0],
        code_challenge_method="S256",
    )
    first = client.get(redirect, follow_redirects=False)
    assert first.status_code == 302
    second = client.get(redirect, follow_redirects=False)
    assert second.status_code == 302
    assert "error=" in second.headers["location"]


def test_open_redirect_blocked(oidc_stack: tuple[TestClient, Session, FakeOidcProvider]) -> None:
    client, _db, _fake = oidc_stack
    response = client.get(
        "/auth/oidc/login?return_to=https://evil.example/phish",
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_logout_revokes_session(oidc_stack: tuple[TestClient, Session, FakeOidcProvider]) -> None:
    client, _db, fake = oidc_stack
    _follow_login(client, fake)
    csrf = client.cookies.get("hss_csrf")
    assert csrf
    out = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf},
        follow_redirects=False,
    )
    assert out.status_code in {200, 302}
    session = client.get("/auth/session")
    assert session.json()["authenticated"] is False


def test_invitation_accept_and_org_switch(
    oidc_stack: tuple[TestClient, Session, FakeOidcProvider],
) -> None:
    client, db, fake = oidc_stack
    org = Organization(name="Invite Org")
    admin = User(email="admin-invite@example.com", display_name="Admin", status="active")
    db.add_all([org, admin])
    db.flush()
    db.add(
        OrganizationMembership(
            organization_id=org.id,
            user_id=admin.id,
            role=OrganizationRole.ORGANIZATION_ADMIN.value,
        )
    )
    _invite, raw = InvitationService(db).create(
        organization_id=org.id,
        email="alice@example.com",
        role=OrganizationRole.SCIENTIST,
        inviter_user_id=admin.id,
    )
    db.commit()

    _follow_login(client, fake)
    csrf = client.cookies.get("hss_csrf")
    accepted = client.post(
        "/auth/invitations/accept",
        json={"token": raw},
        headers={"X-CSRF-Token": csrf or ""},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["organization_id"] == str(org.id)

    switched = client.post(
        "/auth/organization",
        json={"organization_id": str(org.id)},
        headers={"X-CSRF-Token": csrf or ""},
    )
    assert switched.status_code == 200
    assert switched.json()["active_organization_id"] == str(org.id)


def test_invitation_email_mismatch(
    oidc_stack: tuple[TestClient, Session, FakeOidcProvider],
) -> None:
    client, db, fake = oidc_stack
    org = Organization(name="Mismatch Org")
    admin = User(email="admin2@example.com", display_name="Admin2", status="active")
    db.add_all([org, admin])
    db.flush()
    db.add(
        OrganizationMembership(
            organization_id=org.id,
            user_id=admin.id,
            role=OrganizationRole.ORGANIZATION_ADMIN.value,
        )
    )
    _invite, raw = InvitationService(db).create(
        organization_id=org.id,
        email="other@example.com",
        role=OrganizationRole.READ_ONLY,
        inviter_user_id=admin.id,
    )
    db.commit()
    _follow_login(client, fake)
    csrf = client.cookies.get("hss_csrf")
    bad = client.post(
        "/auth/invitations/accept",
        json={"token": raw},
        headers={"X-CSRF-Token": csrf or ""},
    )
    assert bad.status_code == 403


def test_csrf_required_on_logout(oidc_stack: tuple[TestClient, Session, FakeOidcProvider]) -> None:
    client, _db, fake = oidc_stack
    _follow_login(client, fake)
    response = client.post("/auth/logout", follow_redirects=False)
    assert response.status_code == 403
