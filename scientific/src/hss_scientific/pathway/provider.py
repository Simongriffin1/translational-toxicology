"""Pathway database providers (offline fixtures and typed stubs)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any

from hss_scientific.pathway.types import PathwayCollection, PathwayGeneSet


class PathwayProvider(ABC):
    @abstractmethod
    def get_collection(self) -> PathwayCollection:
        """Return versioned pathway gene sets."""

    @abstractmethod
    def metadata(self) -> dict[str, Any]:
        """Return provider metadata including license and live/offline status."""


class LocalFixturePathwayProvider(PathwayProvider):
    """Deterministic in-repo pathway fixtures for CI."""

    def get_collection(self) -> PathwayCollection:
        return PathwayCollection(
            source="local_fixture",
            source_version="fixture-v1",
            retrieval_date=datetime.now(UTC).date().isoformat(),
            license_note="internal-test-fixture",
            pathways=(
                PathwayGeneSet(
                    pathway_id="PW:STRESS1",
                    pathway_name="Cellular stress response (fixture)",
                    genes=frozenset({f"G{i}" for i in range(1, 8)}),
                ),
                PathwayGeneSet(
                    pathway_id="PW:NULL1",
                    pathway_name="Null control pathway (fixture)",
                    genes=frozenset({f"G{i}" for i in range(15, 20)}),
                ),
                PathwayGeneSet(
                    pathway_id="PW:TINY",
                    pathway_name="Tiny pathway (fixture)",
                    genes=frozenset({"G1", "G2", "G3"}),
                ),
            ),
        )

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": "LocalFixturePathwayProvider",
            "live_api": False,
            "source_version": "fixture-v1",
        }


class ReactomeCompatibleProvider(PathwayProvider):
    """Typed Reactome-compatible stub; never requires a live API in tests."""

    def __init__(self, *, allow_live: bool = False) -> None:
        if allow_live:
            raise NotImplementedError("live Reactome API access is not implemented")
        self._allow_live = allow_live

    def get_collection(self) -> PathwayCollection:
        return PathwayCollection(
            source="reactome_stub",
            source_version="reactome-stub-v1",
            retrieval_date=datetime.now(UTC).date().isoformat(),
            license_note="stub-only",
            pathways=(
                PathwayGeneSet(
                    pathway_id="R-HSA-STUB",
                    pathway_name="Reactome stub pathway",
                    genes=frozenset({"GENE1", "GENE2", "GENE3", "GENE4", "GENE5"}),
                ),
            ),
        )

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": "ReactomeCompatibleProvider",
            "live_api": False,
            "source_version": "reactome-stub-v1",
        }
