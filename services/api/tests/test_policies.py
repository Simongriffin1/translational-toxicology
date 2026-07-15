from __future__ import annotations

import uuid

import pytest

from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.models.enums import OrganizationRole
from hss_api.policies.authorization import (
    AuthorizationError,
    Permission,
    has_permission,
    require_permission,
)


def _principal(role: OrganizationRole) -> AuthenticatedPrincipal:
    return AuthenticatedPrincipal(
        user_id=uuid.uuid4(),
        email="u@example.com",
        display_name="U",
        organization_id=uuid.uuid4(),
        role=role,
        auth_provider="development",
    )


def test_role_permissions_matrix() -> None:
    assert has_permission(OrganizationRole.READ_ONLY, Permission.PROJECT_READ)
    assert not has_permission(OrganizationRole.READ_ONLY, Permission.PROJECT_CREATE)
    assert has_permission(OrganizationRole.REVIEWER, Permission.PROJECT_READ)
    assert not has_permission(OrganizationRole.REVIEWER, Permission.PROJECT_UPDATE)
    assert has_permission(OrganizationRole.SCIENTIST, Permission.PROJECT_ARCHIVE)
    assert has_permission(OrganizationRole.ORGANIZATION_ADMIN, Permission.PROJECT_CREATE)
    assert has_permission(OrganizationRole.SCIENTIST, Permission.CANDIDATE_WRITE)
    assert not has_permission(OrganizationRole.REVIEWER, Permission.CANDIDATE_WRITE)
    assert has_permission(OrganizationRole.REVIEWER, Permission.ONTOLOGY_REVIEW)
    assert not has_permission(OrganizationRole.READ_ONLY, Permission.ONTOLOGY_REVIEW)
    assert has_permission(OrganizationRole.SCIENTIST, Permission.EVIDENCE_WRITE)
    assert has_permission(OrganizationRole.SCIENTIST, Permission.DATASET_WRITE)
    assert has_permission(OrganizationRole.REVIEWER, Permission.EVIDENCE_READ)
    assert not has_permission(OrganizationRole.REVIEWER, Permission.EVIDENCE_WRITE)
    assert not has_permission(OrganizationRole.READ_ONLY, Permission.DATASET_WRITE)
    assert has_permission(OrganizationRole.SCIENTIST, Permission.COPILOT_RUN)
    assert has_permission(OrganizationRole.REVIEWER, Permission.COPILOT_READ)
    assert not has_permission(OrganizationRole.READ_ONLY, Permission.COPILOT_RUN)


def test_require_permission_raises() -> None:
    with pytest.raises(AuthorizationError):
        require_permission(_principal(OrganizationRole.READ_ONLY), Permission.PROJECT_CREATE)
