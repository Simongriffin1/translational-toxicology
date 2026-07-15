from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.config import Settings
from hss_api.db.seed import ORG_A_ID, seed_development_data
from hss_api.models import OrganizationMembership, User


def test_seed_creates_memberships(session: Session, app_env: None) -> None:
    settings = Settings()
    seed_development_data(session, settings)
    user = session.scalar(select(User).where(User.email == "scientist@example.com"))
    assert user is not None
    membership = session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == ORG_A_ID,
        )
    )
    assert membership is not None
    assert membership.role == "scientist"


def test_seed_refuses_production(session: Session) -> None:
    # Bypass Settings production-env validation; seed itself must refuse production.
    settings = Settings.model_construct(app_env="production")
    with pytest.raises(RuntimeError, match="production"):
        seed_development_data(session, settings)
