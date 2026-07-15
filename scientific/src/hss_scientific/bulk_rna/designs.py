"""Analysis-design guards against silent observed/generated mixing."""

from __future__ import annotations

from hss_scientific.bulk_rna.types import BulkRnaArtifacts, SampleRecord
from hss_scientific.types import AUGMENTED_ANALYSIS_AVAILABLE, AnalysisDesign, EvidenceKind


class AnalysisDesignError(ValueError):
    """Raised when an analysis design cannot be applied safely."""


def filter_samples_by_design(
    artifacts: BulkRnaArtifacts,
    design: AnalysisDesign,
) -> tuple[BulkRnaArtifacts, list[str]]:
    """Return artifacts restricted to the requested design; fail closed when invalid."""
    if design == AnalysisDesign.APPROVED_AUGMENTED:
        if not AUGMENTED_ANALYSIS_AVAILABLE:
            raise AnalysisDesignError(
                "approved_augmented analysis is unavailable until a documented "
                "statistical method exists"
            )
        raise AnalysisDesignError("approved_augmented analysis is unavailable")

    kinds_present = {s.evidence_kind for s in artifacts.samples}

    if design == AnalysisDesign.OBSERVED_ONLY:
        target = EvidenceKind.OBSERVED
        filtered = _filter_samples(artifacts, target)
        return filtered, [EvidenceKind.OBSERVED.value]

    if design == AnalysisDesign.GENERATED_ONLY:
        if EvidenceKind.GENERATED not in kinds_present:
            raise AnalysisDesignError(
                "generated_only design requires generated samples; none are present"
            )
        filtered = _filter_samples(artifacts, EvidenceKind.GENERATED)
        return filtered, [EvidenceKind.GENERATED.value]

    if design == AnalysisDesign.SIDE_BY_SIDE:
        if (
            EvidenceKind.OBSERVED not in kinds_present
            or EvidenceKind.GENERATED not in kinds_present
        ):
            raise AnalysisDesignError(
                "side_by_side design requires both observed and generated samples"
            )
        raise AnalysisDesignError("side_by_side must be handled by the pipeline orchestrator")

    raise AnalysisDesignError(f"unsupported analysis design: {design}")


def split_side_by_side(artifacts: BulkRnaArtifacts) -> dict[str, BulkRnaArtifacts]:
    """Split mixed artifacts into observed-only and generated-only bundles."""
    kinds_present = {s.evidence_kind for s in artifacts.samples}
    if EvidenceKind.OBSERVED not in kinds_present or EvidenceKind.GENERATED not in kinds_present:
        raise AnalysisDesignError(
            "side_by_side design requires both observed and generated samples"
        )
    return {
        "observed": _filter_samples(artifacts, EvidenceKind.OBSERVED),
        "generated": _filter_samples(artifacts, EvidenceKind.GENERATED),
    }


def _filter_samples(artifacts: BulkRnaArtifacts, kind: EvidenceKind) -> BulkRnaArtifacts:
    kept: list[SampleRecord] = [s for s in artifacts.samples if s.evidence_kind == kind]
    if not kept:
        raise AnalysisDesignError(f"no samples remain after filtering to {kind.value}")
    sample_ids = [s.sample_id for s in kept]
    counts = artifacts.counts.loc[:, sample_ids]
    return BulkRnaArtifacts(
        counts=counts,
        samples=tuple(kept),
        matrix_kind=artifacts.matrix_kind,
    )
