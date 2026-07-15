"""Explicit authorization policies (not scattered role checks)."""

from __future__ import annotations

from enum import StrEnum

from hss_api.auth.port import AuthenticatedPrincipal
from hss_api.models.enums import OrganizationRole


class Permission(StrEnum):
    PROJECT_READ = "project:read"
    PROJECT_CREATE = "project:create"
    PROJECT_UPDATE = "project:update"
    PROJECT_ARCHIVE = "project:archive"
    CANDIDATE_READ = "candidate:read"
    CANDIDATE_WRITE = "candidate:write"
    EXPERIMENT_READ = "experiment:read"
    EXPERIMENT_WRITE = "experiment:write"
    ONTOLOGY_READ = "ontology:read"
    ONTOLOGY_REVIEW = "ontology:review"
    SIMULATION_READ = "simulation:read"
    SIMULATION_WRITE = "simulation:write"
    EVIDENCE_READ = "evidence:read"
    EVIDENCE_WRITE = "evidence:write"
    DATASET_READ = "dataset:read"
    DATASET_WRITE = "dataset:write"
    ANALYSIS_READ = "analysis:read"
    ANALYSIS_RUN = "analysis:run"
    COPILOT_READ = "copilot:read"
    COPILOT_RUN = "copilot:run"
    ADMIN_MODELS_READ = "admin:models:read"
    ADMIN_AUDIT_READ = "admin:audit:read"
    MEMBERSHIP_ADMIN = "membership:admin"


ROLE_PERMISSIONS: dict[OrganizationRole, frozenset[Permission]] = {
    OrganizationRole.ORGANIZATION_ADMIN: frozenset(
        {
            Permission.PROJECT_READ,
            Permission.PROJECT_CREATE,
            Permission.PROJECT_UPDATE,
            Permission.PROJECT_ARCHIVE,
            Permission.CANDIDATE_READ,
            Permission.CANDIDATE_WRITE,
            Permission.EXPERIMENT_READ,
            Permission.EXPERIMENT_WRITE,
            Permission.ONTOLOGY_READ,
            Permission.ONTOLOGY_REVIEW,
            Permission.SIMULATION_READ,
            Permission.SIMULATION_WRITE,
            Permission.EVIDENCE_READ,
            Permission.EVIDENCE_WRITE,
            Permission.DATASET_READ,
            Permission.DATASET_WRITE,
            Permission.ANALYSIS_READ,
            Permission.ANALYSIS_RUN,
            Permission.COPILOT_READ,
            Permission.COPILOT_RUN,
            Permission.ADMIN_MODELS_READ,
            Permission.ADMIN_AUDIT_READ,
            Permission.MEMBERSHIP_ADMIN,
        }
    ),
    OrganizationRole.SCIENTIST: frozenset(
        {
            Permission.PROJECT_READ,
            Permission.PROJECT_CREATE,
            Permission.PROJECT_UPDATE,
            Permission.PROJECT_ARCHIVE,
            Permission.CANDIDATE_READ,
            Permission.CANDIDATE_WRITE,
            Permission.EXPERIMENT_READ,
            Permission.EXPERIMENT_WRITE,
            Permission.ONTOLOGY_READ,
            Permission.ONTOLOGY_REVIEW,
            Permission.SIMULATION_READ,
            Permission.SIMULATION_WRITE,
            Permission.EVIDENCE_READ,
            Permission.EVIDENCE_WRITE,
            Permission.DATASET_READ,
            Permission.DATASET_WRITE,
            Permission.ANALYSIS_READ,
            Permission.ANALYSIS_RUN,
            Permission.COPILOT_READ,
            Permission.COPILOT_RUN,
            Permission.ADMIN_MODELS_READ,
            Permission.ADMIN_AUDIT_READ,
        }
    ),
    OrganizationRole.REVIEWER: frozenset(
        {
            Permission.PROJECT_READ,
            Permission.CANDIDATE_READ,
            Permission.EXPERIMENT_READ,
            Permission.ONTOLOGY_READ,
            Permission.ONTOLOGY_REVIEW,
            Permission.SIMULATION_READ,
            Permission.EVIDENCE_READ,
            Permission.DATASET_READ,
            Permission.ANALYSIS_READ,
            Permission.COPILOT_READ,
            Permission.ADMIN_MODELS_READ,
            Permission.ADMIN_AUDIT_READ,
        }
    ),
    OrganizationRole.READ_ONLY: frozenset(
        {
            Permission.PROJECT_READ,
            Permission.CANDIDATE_READ,
            Permission.EXPERIMENT_READ,
            Permission.ONTOLOGY_READ,
            Permission.SIMULATION_READ,
            Permission.EVIDENCE_READ,
            Permission.DATASET_READ,
            Permission.ANALYSIS_READ,
            Permission.COPILOT_READ,
        }
    ),
}


class AuthorizationError(Exception):
    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message)
        self.message = message


def has_permission(role: OrganizationRole, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def require_permission(principal: AuthenticatedPrincipal, permission: Permission) -> None:
    if not has_permission(principal.role, permission):
        raise AuthorizationError(f"Role {principal.role.value} lacks permission {permission.value}")


def ensure_same_organization(
    principal: AuthenticatedPrincipal,
    organization_id: object,
) -> None:
    """Org mismatch must not leak existence — callers map this to HTTP 404."""
    if str(principal.organization_id) != str(organization_id):
        raise LookupError("resource not found in organization")
