from __future__ import annotations

import pytest

from hss_api.domain.ontology_mapping import (
    OntologyMappingError,
    apply_provisional_mapping,
    approve_mapping,
    assert_canonical_not_from_free_text_alone,
    create_unresolved_from_user_text,
    is_unresolved,
    reject_mapping,
)
from hss_api.models.enums import MappingStatus
from hss_api.schemas.ontology import OntologyMappingCreate


def test_free_text_starts_unresolved_without_canonical() -> None:
    state = create_unresolved_from_user_text("human liver")
    assert state.mapping_status is MappingStatus.UNRESOLVED
    assert state.canonical_value is None
    assert is_unresolved(state)


def test_cannot_silently_promote_user_text_source() -> None:
    state = create_unresolved_from_user_text("human")
    with pytest.raises(OntologyMappingError):
        apply_provisional_mapping(
            state,
            canonical_value="human",
            source_ontology="user_text",
            ontology_id="human",
            mapping_confidence=1.0,
        )


def test_provisional_then_approve() -> None:
    state = create_unresolved_from_user_text("human")
    provisional = apply_provisional_mapping(
        state,
        canonical_value="homo sapiens",
        source_ontology="NCBITaxon",
        ontology_id="9606",
        mapping_confidence=0.9,
    )
    assert provisional.mapping_status is MappingStatus.PROVISIONAL
    approved = approve_mapping(provisional)
    assert approved.mapping_status is MappingStatus.MAPPED
    assert approved.canonical_value == "homo sapiens"


def test_reject_clears_canonical() -> None:
    state = create_unresolved_from_user_text("mystery tissue")
    provisional = apply_provisional_mapping(
        state,
        canonical_value="liver",
        source_ontology="UBERON",
        ontology_id="0002107",
        mapping_confidence=0.2,
    )
    rejected = reject_mapping(provisional)
    assert rejected.mapping_status is MappingStatus.REJECTED
    assert rejected.canonical_value is None


def test_schema_rejects_canonical_on_unresolved() -> None:
    with pytest.raises(Exception):
        OntologyMappingCreate(
            original_user_text="liver",
            canonical_value="liver",
            source_ontology="user_text",
            ontology_id="x",
            mapping_status=MappingStatus.UNRESOLVED,
        )


def test_assert_canonical_guard() -> None:
    with pytest.raises(OntologyMappingError):
        assert_canonical_not_from_free_text_alone(
            original_user_text="liver",
            canonical_value="liver",
            source_ontology="free_text",
            mapping_status=MappingStatus.MAPPED,
        )
