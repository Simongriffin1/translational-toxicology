"""Static capability maps derived only from documented Synthesize Bio model docs."""

from __future__ import annotations

from hss_scientific.transcriptomic.errors import UnsupportedRequestError
from hss_scientific.transcriptomic.types import (
    BASELINE_MODELS,
    DOCUMENTATION_KNOWN_MODELS,
    METADATA_MODELS,
    REFERENCE_MODELS,
    ModelCapabilities,
    ModelInfo,
)


def modality_for(model_id: str) -> str:
    if model_id.startswith("gem-1-sc"):
        return "single_cell"
    return "bulk"


def family_for(model_id: str) -> str:
    if model_id in BASELINE_MODELS:
        return "baseline"
    if model_id in REFERENCE_MODELS:
        return "reference_conditioning"
    if model_id in METADATA_MODELS:
        return "predict_metadata"
    raise UnsupportedRequestError(f"unknown or undocumented model_id: {model_id}")


def documented_model_infos() -> list[ModelInfo]:
    infos: list[ModelInfo] = []
    for model_id in sorted(DOCUMENTATION_KNOWN_MODELS):
        family = family_for(model_id)
        modality = modality_for(model_id)
        infos.append(
            ModelInfo(
                model_id=model_id,
                display_name=model_id,
                modality=modality,  # type: ignore[arg-type]
                family=family,  # type: ignore[arg-type]
            )
        )
    return infos


def get_model_capabilities(model_id: str) -> ModelCapabilities:
    if model_id not in DOCUMENTATION_KNOWN_MODELS:
        raise UnsupportedRequestError(f"unsupported model_id: {model_id}")

    family = family_for(model_id)
    modality = modality_for(model_id)
    is_sc = modality == "single_cell"

    if family == "baseline":
        strategies = ("mean estimation",) if is_sc else ("sample generation", "mean estimation")
        return ModelCapabilities(
            model_id=model_id,
            family="baseline",
            modality="single_cell" if is_sc else "bulk",
            supported_sampling_strategies=strategies,
            supports_seed=True,
            supports_deterministic_latents=True,
            supports_total_count=True,
            supports_fixed_total_count=False,
            supports_conditioning=False,
            requires_reference_counts=False,
            documented_query_fields=(
                "sampling_strategy",
                "inputs",
                "total_count",
                "deterministic_latents",
                "seed",
            ),
            notes=(
                "Baseline: metadata + num_samples per input.",
                "Single-cell supports mean estimation only.",
            ),
        )

    if family == "reference_conditioning":
        strategies = ("mean estimation",) if is_sc else ("sample generation", "mean estimation")
        return ModelCapabilities(
            model_id=model_id,
            family="reference_conditioning",
            modality="single_cell" if is_sc else "bulk",
            supported_sampling_strategies=strategies,
            supports_seed=True,
            supports_deterministic_latents=True,
            supports_total_count=True,
            supports_fixed_total_count=True,
            supports_conditioning=True,
            requires_reference_counts=True,
            documented_query_fields=(
                "sampling_strategy",
                "inputs",
                "conditioning",
                "fixed_total_count",
                "total_count",
                "deterministic_latents",
                "seed",
            ),
            notes=(
                "Reference counts length and gene order must match the model.",
                "Response may include gene_order.",
                "Perturbation-only metadata on inputs.",
            ),
        )

    return ModelCapabilities(
        model_id=model_id,
        family="predict_metadata",
        modality="single_cell" if is_sc else "bulk",
        supported_sampling_strategies=(),
        supports_seed=True,
        supports_deterministic_latents=False,
        supports_total_count=False,
        supports_fixed_total_count=False,
        supports_conditioning=False,
        requires_reference_counts=True,
        documented_query_fields=("inputs", "seed"),
        notes=(
            "Inputs are count vectors; result is a list of prediction dicts.",
            "Does not perform differential expression.",
        ),
    )
