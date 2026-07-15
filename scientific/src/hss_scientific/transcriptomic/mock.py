"""Deterministic mock transcriptomic generation — NEVER real Synthesize Bio output."""

from __future__ import annotations

import copy
import time
import uuid
from typing import Any

from hss_scientific.transcriptomic.capabilities import (
    documented_model_infos,
    get_model_capabilities,
)
from hss_scientific.transcriptomic.errors import PermanentProviderError, ValidationProviderError
from hss_scientific.transcriptomic.fixtures import MOCK_GENE_ORDER, mock_example_query
from hss_scientific.transcriptomic.hashing import hash_request
from hss_scientific.transcriptomic.provider import TranscriptomicGenerationProvider
from hss_scientific.transcriptomic.types import (
    GenerationModeLabel,
    GenerationResult,
    JobStatusInfo,
    ModelCapabilities,
    ModelInfo,
    RequestKind,
    TranscriptomicRequest,
)
from hss_scientific.transcriptomic.validation import validate_transcriptomic_request


class MockTranscriptomicGenerationProvider(TranscriptomicGenerationProvider):
    """Fixture provider with configurable delay/failure. Always labeled MOCK."""

    def __init__(
        self,
        *,
        delay_seconds: float = 0.0,
        fail_times: int = 0,
        fail_message: str = "configured mock failure",
    ) -> None:
        self._delay_seconds = delay_seconds
        self._remaining_failures = fail_times
        self._fail_message = fail_message
        self._jobs: dict[str, dict[str, Any]] = {}

    def active_mode(self) -> str:
        return "mock"

    def list_models(self) -> list[ModelInfo]:
        return documented_model_infos()

    def get_model_capabilities(self, model_id: str) -> ModelCapabilities:
        return get_model_capabilities(model_id)

    def get_example_query(self, model_id: str) -> dict[str, Any]:
        get_model_capabilities(model_id)
        return mock_example_query(model_id)

    def validate_request(self, request: TranscriptomicRequest) -> None:
        validate_transcriptomic_request(request)

    def generate_baseline(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.BASELINE:
            raise ValidationProviderError("generate_baseline requires kind=baseline")
        return self._run(request)

    def generate_reference_conditioned(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.REFERENCE_CONDITIONED:
            raise ValidationProviderError(
                "generate_reference_conditioned requires kind=reference_conditioned"
            )
        return self._run(request)

    def predict_metadata(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.PREDICT_METADATA:
            raise ValidationProviderError("predict_metadata requires kind=predict_metadata")
        return self._run(request)

    def get_job_status(self, provider_job_id: str) -> JobStatusInfo:
        job = self._jobs.get(provider_job_id)
        if job is None:
            raise PermanentProviderError(f"unknown mock job: {provider_job_id}")
        return JobStatusInfo(
            provider_job_id=provider_job_id,
            status=job["status"],
            message=job.get("message"),
            progress=job.get("progress"),
        )

    def fetch_result(self, provider_job_id: str) -> GenerationResult:
        job = self._jobs.get(provider_job_id)
        if job is None:
            raise PermanentProviderError(f"unknown mock job: {provider_job_id}")
        if job["status"] != "succeeded":
            raise PermanentProviderError(f"mock job not succeeded: {job['status']}")
        result = job["result"]
        assert isinstance(result, GenerationResult)
        return result

    def store_completed_job(self, result: GenerationResult) -> str:
        """Test helper: register a completed job handle."""
        job_id = str(uuid.uuid4())
        self._jobs[job_id] = {
            "status": "succeeded",
            "progress": 1.0,
            "result": result,
            "message": None,
        }
        return job_id

    def _run(self, request: TranscriptomicRequest) -> GenerationResult:
        self.validate_request(request)
        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)
        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise PermanentProviderError(self._fail_message)

        query = request.query
        seed = query.get("seed")
        if seed is None:
            seed = 0
        if not isinstance(seed, int):
            raise ValidationProviderError("seed must be int")

        request_hash = hash_request(
            {
                "model_id": request.model_id,
                "kind": request.kind.value,
                "query": query,
                "request_metadata": request.request_metadata,
            }
        )

        if request.kind == RequestKind.PREDICT_METADATA:
            return self._predict_metadata_result(request, seed, request_hash)

        return self._expression_result(request, seed, request_hash)

    def _expression_result(
        self,
        request: TranscriptomicRequest,
        seed: int,
        request_hash: str,
    ) -> GenerationResult:
        query = request.query
        gene_order = MOCK_GENE_ORDER
        n_genes = len(gene_order)
        rows: list[list[float]] = []
        metadata_rows: list[dict[str, Any]] = []

        for input_idx, item in enumerate(query["inputs"]):
            num_samples = int(item.get("num_samples", 1))
            base_meta = dict(item.get("metadata") or {})
            ref_counts = item.get("counts")
            for sample_idx in range(num_samples):
                values: list[float] = []
                for g_idx in range(n_genes):
                    # Deterministic pseudo-expression from seed + indices.
                    value = float((seed + 1) * (g_idx + 1) + input_idx * 17 + sample_idx * 3)
                    if isinstance(ref_counts, list) and len(ref_counts) == n_genes:
                        value = float(ref_counts[g_idx]) * 0.5 + value * 0.1
                    values.append(round(value, 4))
                rows.append(values)
                meta = copy.deepcopy(base_meta)
                meta.update(
                    {
                        "sample_id": f"mock-s{input_idx}-{sample_idx}",
                        "data_status": GenerationModeLabel.MOCK.value,
                        "evidence_kind": "generated",
                        "provider": "MockTranscriptomicGenerationProvider",
                        "warning": (
                            "MOCK generated transcriptomic data — not Synthesize Bio output"
                        ),
                    }
                )
                # Preserve caller request metadata on each row.
                meta["request_metadata"] = copy.deepcopy(request.request_metadata)
                metadata_rows.append(meta)

        raw = {
            "metadata": metadata_rows,
            "expression": rows,
            "gene_order": list(gene_order),
            "provider": "mock",
            "status": GenerationModeLabel.MOCK.value,
        }
        return GenerationResult(
            model_id=request.model_id,
            package_version="mock-1.0.0",
            request_hash=request_hash,
            mode_label=GenerationModeLabel.MOCK,
            evidence_kind="generated",
            sampling_strategy=query.get("sampling_strategy"),
            seed=query.get("seed"),
            deterministic_latents=query.get("deterministic_latents"),
            conditioning=list(query["conditioning"]) if "conditioning" in query else None,
            gene_order=gene_order,
            metadata=metadata_rows,
            expression=rows,
            raw_response=raw,
            request_metadata=copy.deepcopy(request.request_metadata),
            warning=(
                "MOCK / GENERATED data from MockTranscriptomicGenerationProvider. "
                "This is NOT a Synthesize Bio API response."
            ),
        )

    def _predict_metadata_result(
        self,
        request: TranscriptomicRequest,
        seed: int,
        request_hash: str,
    ) -> GenerationResult:
        outputs: list[dict[str, Any]] = []
        for idx, item in enumerate(request.query["inputs"]):
            outputs.append(
                {
                    "metadata": {
                        "tissue_ontology_id": "UBERON:0002107",
                        "sex": "female" if (seed + idx) % 2 == 0 else "male",
                        "data_status": GenerationModeLabel.MOCK.value,
                        "request_metadata": copy.deepcopy(request.request_metadata),
                    },
                    "classifier_probs": {
                        "tissue": {"UBERON:0002107": 0.9, "UBERON:0000000": 0.1},
                    },
                    "latents": {
                        "biological": [float(seed + idx), 0.1],
                        "technical": [0.2, 0.3],
                    },
                }
            )
        raw = {
            "predictions": outputs,
            "provider": "mock",
            "status": GenerationModeLabel.MOCK.value,
            "gene_order": list(MOCK_GENE_ORDER),
        }
        return GenerationResult(
            model_id=request.model_id,
            package_version="mock-1.0.0",
            request_hash=request_hash,
            mode_label=GenerationModeLabel.MOCK,
            evidence_kind="generated",
            sampling_strategy=None,
            seed=request.query.get("seed"),
            deterministic_latents=None,
            conditioning=None,
            gene_order=MOCK_GENE_ORDER,
            metadata=[o["metadata"] for o in outputs],
            expression=[],
            raw_response=raw,
            request_metadata=copy.deepcopy(request.request_metadata),
            warning=("MOCK / GENERATED metadata prediction — not Synthesize Bio API output."),
        )
