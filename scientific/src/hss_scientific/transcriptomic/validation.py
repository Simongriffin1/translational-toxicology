"""Shared request validation using documented query fields only."""

from __future__ import annotations

from typing import Any

from hss_scientific.transcriptomic.capabilities import family_for, get_model_capabilities
from hss_scientific.transcriptomic.errors import UnsupportedRequestError, ValidationProviderError
from hss_scientific.transcriptomic.types import (
    BASELINE_MODELS,
    METADATA_MODELS,
    REFERENCE_MODELS,
    RequestKind,
    TranscriptomicRequest,
)


def validate_transcriptomic_request(request: TranscriptomicRequest) -> None:
    caps = get_model_capabilities(request.model_id)
    family = family_for(request.model_id)
    query = request.query

    if request.kind == RequestKind.BASELINE and request.model_id not in BASELINE_MODELS:
        raise UnsupportedRequestError(
            f"model {request.model_id} does not support baseline generation"
        )
    if (
        request.kind == RequestKind.REFERENCE_CONDITIONED
        and request.model_id not in REFERENCE_MODELS
    ):
        raise UnsupportedRequestError(
            f"model {request.model_id} does not support reference conditioning"
        )
    if request.kind == RequestKind.PREDICT_METADATA and request.model_id not in METADATA_MODELS:
        raise UnsupportedRequestError(
            f"model {request.model_id} does not support metadata prediction"
        )

    if "inputs" not in query or not isinstance(query["inputs"], list) or not query["inputs"]:
        raise ValidationProviderError("query.inputs must be a non-empty list")

    if family in {"baseline", "reference_conditioning"}:
        strategy = query.get("sampling_strategy")
        if not isinstance(strategy, str):
            raise ValidationProviderError("sampling_strategy is required")
        if strategy not in caps.supported_sampling_strategies:
            raise ValidationProviderError(
                f"sampling_strategy {strategy!r} unsupported for {request.model_id}"
            )

    if family == "reference_conditioning":
        _validate_reference_inputs(query, request)
        conditioning = query.get("conditioning")
        if conditioning is not None and not isinstance(conditioning, list):
            raise ValidationProviderError("conditioning must be a list when provided")

    if family == "predict_metadata":
        for idx, item in enumerate(query["inputs"]):
            if not isinstance(item, dict) or "counts" not in item:
                raise ValidationProviderError(f"inputs[{idx}] must include counts")
            _validate_counts(item["counts"], request, context=f"inputs[{idx}].counts")

    if "seed" in query and query["seed"] is not None and not isinstance(query["seed"], int):
        raise ValidationProviderError("seed must be an int when provided")
    if "deterministic_latents" in query and query["deterministic_latents"] is not None:
        if not isinstance(query["deterministic_latents"], bool):
            raise ValidationProviderError("deterministic_latents must be a bool")
    if "total_count" in query and query["total_count"] is not None:
        if not isinstance(query["total_count"], int) or query["total_count"] <= 0:
            raise ValidationProviderError("total_count must be a positive int")
    if "fixed_total_count" in query and query["fixed_total_count"] is not None:
        if not isinstance(query["fixed_total_count"], bool):
            raise ValidationProviderError("fixed_total_count must be a bool")


def _validate_reference_inputs(query: dict[str, Any], request: TranscriptomicRequest) -> None:
    for idx, item in enumerate(query["inputs"]):
        if not isinstance(item, dict):
            raise ValidationProviderError(f"inputs[{idx}] must be an object")
        if "counts" not in item:
            raise ValidationProviderError(f"inputs[{idx}].counts is required for reference models")
        _validate_counts(item["counts"], request, context=f"inputs[{idx}].counts")
        metadata = item.get("metadata", {})
        if metadata is not None and not isinstance(metadata, dict):
            raise ValidationProviderError(f"inputs[{idx}].metadata must be an object")


def _validate_counts(
    counts: Any,
    request: TranscriptomicRequest,
    *,
    context: str,
) -> None:
    if not isinstance(counts, list) or not counts:
        raise ValidationProviderError(f"{context} must be a non-empty list")
    for value in counts:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationProviderError(f"{context} values must be non-negative numbers")
        if float(value) < 0:
            raise ValidationProviderError(f"{context} values must be non-negative")
    if request.expected_counts_length is not None and len(counts) != request.expected_counts_length:
        raise ValidationProviderError(
            f"{context} length {len(counts)} != expected {request.expected_counts_length}"
        )
    if request.expected_gene_order is not None and len(counts) != len(request.expected_gene_order):
        raise ValidationProviderError(
            f"reference gene-order mismatch: counts length {len(counts)} vs "
            f"gene_order length {len(request.expected_gene_order)}"
        )
