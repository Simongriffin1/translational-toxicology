"""Curated recognition of target identifiers (mock ontology adapter for Phase 3)."""

from __future__ import annotations

import re

from hss_api.models.enums import TargetIdentifierSource

_KNOWN_HGNC: frozenset[str] = frozenset(
    {"JAK1", "JAK2", "STAT3", "TNF", "IL6", "EGFR", "CYP3A4", "ABCB1"}
)
_ENSEMBL_RE = re.compile(r"^ENS[A-Z]*G\d{11}$")
_UNIPROT_RE = re.compile(
    r"^[OPQ][0-9][A-Z0-9]{3}[0-9]$|^[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}$"
)


def recognize_target_identifier(
    identifier: str,
    identifier_source: TargetIdentifierSource | str,
) -> bool:
    ident = identifier.strip()
    if not ident:
        return False
    source = (
        identifier_source
        if isinstance(identifier_source, TargetIdentifierSource)
        else TargetIdentifierSource(identifier_source)
    )
    if source == TargetIdentifierSource.HGNC:
        return ident.upper() in _KNOWN_HGNC
    if source == TargetIdentifierSource.ENSEMBL:
        return bool(_ENSEMBL_RE.match(ident))
    if source == TargetIdentifierSource.UNIPROT:
        return bool(_UNIPROT_RE.match(ident))
    if source == TargetIdentifierSource.NCBI_GENE:
        return ident.isdigit()
    return False
