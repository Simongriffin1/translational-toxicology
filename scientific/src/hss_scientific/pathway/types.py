"""Pathway analysis types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class PathwayMethod(StrEnum):
    ORA = "ora"
    RANKED = "ranked"


class EffectDirection(StrEnum):
    UP = "up"
    DOWN = "down"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True, slots=True)
class PathwayGeneSet:
    pathway_id: str
    pathway_name: str
    genes: frozenset[str]


@dataclass(frozen=True, slots=True)
class PathwayCollection:
    source: str
    source_version: str
    retrieval_date: str
    license_note: str
    pathways: tuple[PathwayGeneSet, ...]


@dataclass(frozen=True, slots=True)
class PathwayEnrichmentResult:
    pathway_id: str
    pathway_name: str
    method: str
    n_overlap: int
    n_foreground: int
    n_pathway_in_universe: int
    n_universe: int
    raw_p_value: float
    adjusted_p_value: float
    enrichment_score: float
    direction: str
    evidence_classification: str
    limitations: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass
class PathwayAnalysisResult:
    method: str
    config_version: str
    source_version: str
    universe: tuple[str, ...]
    filter_description: str | None
    results: list[PathwayEnrichmentResult] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
