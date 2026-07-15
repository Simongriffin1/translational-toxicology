"""Deterministic development seed data (never for production)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from hss_api.config import Settings
from hss_api.models import Organization, OrganizationMembership, User
from hss_api.models.enums import OrganizationRole

# Stable UUIDs so local scripts and README examples stay predictable.
ORG_A_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
ORG_B_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")
SCIENTIST_ID = uuid.UUID("33333333-3333-4333-8333-333333333333")
REVIEWER_ID = uuid.UUID("44444444-4444-4444-8444-444444444444")
ADMIN_ID = uuid.UUID("55555555-5555-4555-8555-555555555555")
READ_ONLY_ID = uuid.UUID("66666666-6666-4666-8666-666666666666")
OUTSIDER_ID = uuid.UUID("77777777-7777-4777-8777-777777777777")


def seed_development_data(session: Session, settings: Settings) -> None:
    """Insert labeled development orgs/users if missing.

    Refuses to run when APP_ENV=production.
    """
    if settings.app_env == "production":
        raise RuntimeError("Development seed refuses to run when APP_ENV=production")

    orgs = [
        Organization(id=ORG_A_ID, name="Org A (development)"),
        Organization(id=ORG_B_ID, name="Org B (development)"),
    ]
    users = [
        User(id=SCIENTIST_ID, email="scientist@example.com", display_name="Dev Scientist"),
        User(id=REVIEWER_ID, email="reviewer@example.com", display_name="Dev Reviewer"),
        User(id=ADMIN_ID, email="admin@example.com", display_name="Dev Admin"),
        User(id=READ_ONLY_ID, email="readonly@example.com", display_name="Dev ReadOnly"),
        User(id=OUTSIDER_ID, email="outsider@example.com", display_name="Org B Scientist"),
    ]
    memberships = [
        (ORG_A_ID, SCIENTIST_ID, OrganizationRole.SCIENTIST),
        (ORG_A_ID, REVIEWER_ID, OrganizationRole.REVIEWER),
        (ORG_A_ID, ADMIN_ID, OrganizationRole.ORGANIZATION_ADMIN),
        (ORG_A_ID, READ_ONLY_ID, OrganizationRole.READ_ONLY),
        (ORG_B_ID, OUTSIDER_ID, OrganizationRole.SCIENTIST),
    ]

    for org in orgs:
        if session.get(Organization, org.id) is None:
            session.add(org)

    for user in users:
        existing_user = session.scalar(select(User).where(User.email == user.email))
        if existing_user is None:
            session.add(user)

    session.flush()

    for organization_id, user_id, role in memberships:
        existing_membership = session.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
            )
        )
        if existing_membership is None:
            session.add(
                OrganizationMembership(
                    organization_id=organization_id,
                    user_id=user_id,
                    role=role.value,
                )
            )

    session.commit()
