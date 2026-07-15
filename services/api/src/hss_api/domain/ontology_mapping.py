"""Ontology mapping state rules.

Free-text user input must never silently become a canonical ontology value.
Canonical values are set only through an explicit mapping transition.
"""

from __future__ import annotations

from dataclasses import dataclass

from hss_api.models.enums import MappingStatus, ReviewerApprovalStatus


class OntologyMappingError(ValueError):
    """Raised when an illegal ontology mapping transition is requested."""


@dataclass(frozen=True, slots=True)
class OntologyMappingState:
    original_user_text: str
    display_label: str
    mapping_status: MappingStatus
    reviewer_approval_status: ReviewerApprovalStatus
    canonical_value: str | None = None
    source_ontology: str | None = None
    ontology_id: str | None = None
    mapping_confidence: float | None = None


def create_unresolved_from_user_text(user_text: str) -> OntologyMappingState:
    """Create a mapping record from free text without promoting it to canonical."""
    text = user_text.strip()
    if not text:
        raise OntologyMappingError("original_user_text must be non-empty")
    return OntologyMappingState(
        original_user_text=text,
        display_label=text,
        mapping_status=MappingStatus.UNRESOLVED,
        reviewer_approval_status=ReviewerApprovalStatus.PENDING,
        canonical_value=None,
        source_ontology=None,
        ontology_id=None,
        mapping_confidence=None,
    )


def apply_provisional_mapping(
    state: OntologyMappingState,
    *,
    canonical_value: str,
    source_ontology: str,
    ontology_id: str,
    mapping_confidence: float | None,
    display_label: str | None = None,
) -> OntologyMappingState:
    """Attach a provisional curated mapping. Still requires reviewer approval for full use."""
    if state.mapping_status == MappingStatus.REJECTED:
        raise OntologyMappingError("cannot map a rejected ontology entry")
    canon = canonical_value.strip()
    if not canon:
        raise OntologyMappingError("canonical_value must be non-empty")
    if canon.lower() == state.original_user_text.strip().lower() and source_ontology == "user_text":
        raise OntologyMappingError(
            "free text must not silently become canonical; provide a curated ontology source"
        )
    if mapping_confidence is not None and not 0.0 <= mapping_confidence <= 1.0:
        raise OntologyMappingError("mapping_confidence must be between 0 and 1")
    return OntologyMappingState(
        original_user_text=state.original_user_text,
        display_label=display_label or state.display_label,
        mapping_status=MappingStatus.PROVISIONAL,
        reviewer_approval_status=ReviewerApprovalStatus.PENDING,
        canonical_value=canon,
        source_ontology=source_ontology.strip(),
        ontology_id=ontology_id.strip(),
        mapping_confidence=mapping_confidence,
    )


def approve_mapping(state: OntologyMappingState) -> OntologyMappingState:
    if state.mapping_status not in {MappingStatus.PROVISIONAL, MappingStatus.MAPPED}:
        raise OntologyMappingError("only provisional or mapped entries can be approved")
    if state.canonical_value is None:
        raise OntologyMappingError("cannot approve mapping without canonical_value")
    return OntologyMappingState(
        original_user_text=state.original_user_text,
        display_label=state.display_label,
        mapping_status=MappingStatus.MAPPED,
        reviewer_approval_status=ReviewerApprovalStatus.APPROVED,
        canonical_value=state.canonical_value,
        source_ontology=state.source_ontology,
        ontology_id=state.ontology_id,
        mapping_confidence=state.mapping_confidence,
    )


def reject_mapping(state: OntologyMappingState) -> OntologyMappingState:
    return OntologyMappingState(
        original_user_text=state.original_user_text,
        display_label=state.display_label,
        mapping_status=MappingStatus.REJECTED,
        reviewer_approval_status=ReviewerApprovalStatus.REJECTED,
        canonical_value=None,
        source_ontology=state.source_ontology,
        ontology_id=state.ontology_id,
        mapping_confidence=state.mapping_confidence,
    )


def is_unresolved(state: OntologyMappingState) -> bool:
    return state.mapping_status in {MappingStatus.UNRESOLVED, MappingStatus.PROVISIONAL}


def assert_canonical_not_from_free_text_alone(
    *,
    original_user_text: str,
    canonical_value: str | None,
    source_ontology: str | None,
    mapping_status: MappingStatus,
) -> None:
    """Guard used by create/update APIs."""
    if canonical_value is None:
        return
    if mapping_status == MappingStatus.UNRESOLVED:
        raise OntologyMappingError(
            "canonical_value cannot be set while mapping_status is unresolved"
        )
    if source_ontology in (None, "", "user_text", "free_text"):
        raise OntologyMappingError(
            "canonical_value requires a curated source_ontology (not free text)"
        )
    if (
        mapping_status == MappingStatus.MAPPED
        and canonical_value.strip().lower() == original_user_text.strip().lower()
        and (source_ontology or "").lower() in {"user_text", "free_text"}
    ):
        raise OntologyMappingError("free text must not silently become canonical ontology value")
