from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import Session

from hss_api.auth.development import DevelopmentAuthProvider
from hss_api.auth.port import AuthError
from hss_api.auth.static_token import StaticTokenAuthProvider
from hss_api.models import Organization, OrganizationMembership, User
from hss_api.models.enums import OrganizationRole


def test_provider_refuses_production_env(session: Session) -> None:
    with pytest.raises(RuntimeError, match="APP_ENV=production"):
        DevelopmentAuthProvider(app_env="production", enabled=True, session=session)


def test_provider_refuses_when_disabled(session: Session) -> None:
    with pytest.raises(RuntimeError, match="DEV_AUTH_ENABLED is false"):
        DevelopmentAuthProvider(app_env="development", enabled=False, session=session)


def test_provider_authenticate_refuses_if_env_flipped(session: Session) -> None:
    provider = DevelopmentAuthProvider(app_env="development", enabled=True, session=session)
    provider._app_env = "production"  # simulate hostile reconfiguration

    with pytest.raises(AuthError, match="disabled in production"):
        provider.authenticate(
            authorization_header="Bearer dev:scientist@example.com",
            organization_id_header="00000000-0000-0000-0000-000000000001",
            default_email=None,
        )


def test_static_token_provider_authenticates(session: Session) -> None:
    user = User(email="stagetoken@example.com", display_name="Stage")
    org = Organization(name="StaticTokenOrg")
    session.add_all([user, org])
    session.flush()
    session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=org.id,
            role=OrganizationRole.SCIENTIST.value,
        )
    )
    session.commit()

    provider = StaticTokenAuthProvider.from_json(
        json.dumps({"secret-token": "stagetoken@example.com"}),
        session,
    )
    principal = provider.authenticate(
        authorization_header="Bearer secret-token",
        organization_id_header=str(org.id),
        default_email=None,
    )
    assert principal.email == "stagetoken@example.com"
    assert principal.auth_provider == "legacy_static_service_token"

    with pytest.raises(AuthError):
        provider.authenticate(
            authorization_header="Bearer wrong",
            organization_id_header=str(org.id),
            default_email=None,
        )

    with pytest.raises(AuthError):
        provider.authenticate(
            authorization_header="Bearer dev:stagetoken@example.com",
            organization_id_header=str(org.id),
            default_email=None,
        )
