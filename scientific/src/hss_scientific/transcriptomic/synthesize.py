"""Live Synthesize Bio provider via documented pysynthbio APIs only."""

from __future__ import annotations

import copy
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from typing import Any, Callable

from hss_scientific.transcriptomic.capabilities import (
    documented_model_infos,
    get_model_capabilities,
)
from hss_scientific.transcriptomic.errors import (
    CredentialsMissingError,
    PermanentProviderError,
    RetryableProviderError,
    SilentFallbackForbiddenError,
    ValidationProviderError,
)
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

# Documented pysynthbio surface used by this adapter:
# - list_models()
# - get_example_query(model_id=...)
# - predict_query(query, model_id=...)  — positional query + model_id only
# - set_synthesize_token(token=..., use_keyring=False) — non-interactive auth
# Deferred (not used; avoid inventing call shapes): return_download_url / Arrow
# streaming kwargs, poll_* keyword arguments on predict_query, undocumented
# response side channels. Client-side timeout is enforced via ThreadPoolExecutor.


class SynthesizeBioProvider(TranscriptomicGenerationProvider):
    """Production adapter. Never falls back to mock data."""

    def __init__(
        self,
        *,
        api_key: str | None,
        timeout_seconds: int = 900,
        max_retries: int = 2,
        sdk: Any | None = None,
    ) -> None:
        if not api_key:
            raise CredentialsMissingError(
                "SYNTHESIZE_API_KEY is required for live transcriptomic generation "
                "(fail-closed; no silent mock fallback)"
            )
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._sdk = sdk
        self._jobs: dict[str, dict[str, Any]] = {}
        self._ensure_sdk()
        self._configure_token()

    def active_mode(self) -> str:
        return "live"

    def list_models(self) -> list[ModelInfo]:
        sdk = self._ensure_sdk()
        try:
            remote = self._call_with_retries(lambda: sdk.list_models())
        except (PermanentProviderError, RetryableProviderError):
            raise
        except Exception as exc:  # noqa: BLE001 — classified below
            raise self._classify(exc) from exc

        known = {m.model_id: m for m in documented_model_infos()}
        if isinstance(remote, dict):
            ids = [str(x) for x in remote.get("models", remote.keys())]
        elif isinstance(remote, list):
            ids = []
            for item in remote:
                if isinstance(item, str):
                    ids.append(item)
                elif isinstance(item, dict) and "model_id" in item:
                    ids.append(str(item["model_id"]))
                elif isinstance(item, dict) and "id" in item:
                    ids.append(str(item["id"]))
        else:
            ids = list(known.keys())

        result: list[ModelInfo] = []
        for model_id in ids:
            if model_id in known:
                result.append(known[model_id])
        # Preserve documented capability mapping; do not invent unknown models.
        return result or list(known.values())

    def get_model_capabilities(self, model_id: str) -> ModelCapabilities:
        return get_model_capabilities(model_id)

    def get_example_query(self, model_id: str) -> dict[str, Any]:
        get_model_capabilities(model_id)
        sdk = self._ensure_sdk()
        try:
            payload = self._call_with_retries(lambda: sdk.get_example_query(model_id=model_id))
        except Exception as exc:  # noqa: BLE001
            raise self._classify(exc) from exc
        if not isinstance(payload, dict):
            raise ValidationProviderError("get_example_query returned non-object response")
        return payload

    def validate_request(self, request: TranscriptomicRequest) -> None:
        validate_transcriptomic_request(request)

    def generate_baseline(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.BASELINE:
            raise ValidationProviderError("generate_baseline requires kind=baseline")
        return self._predict(request)

    def generate_reference_conditioned(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.REFERENCE_CONDITIONED:
            raise ValidationProviderError(
                "generate_reference_conditioned requires kind=reference_conditioned"
            )
        return self._predict(request)

    def predict_metadata(self, request: TranscriptomicRequest) -> GenerationResult:
        if request.kind != RequestKind.PREDICT_METADATA:
            raise ValidationProviderError("predict_metadata requires kind=predict_metadata")
        return self._predict(request)

    def get_job_status(self, provider_job_id: str) -> JobStatusInfo:
        job = self._jobs.get(provider_job_id)
        if job is None:
            raise PermanentProviderError(f"unknown provider job: {provider_job_id}")
        return JobStatusInfo(
            provider_job_id=provider_job_id,
            status=job["status"],
            message=job.get("message"),
            progress=job.get("progress"),
        )

    def fetch_result(self, provider_job_id: str) -> GenerationResult:
        job = self._jobs.get(provider_job_id)
        if job is None:
            raise PermanentProviderError(f"unknown provider job: {provider_job_id}")
        if job["status"] != "succeeded":
            raise PermanentProviderError(f"provider job not succeeded: {job['status']}")
        result = job["result"]
        assert isinstance(result, GenerationResult)
        return result

    def refuse_mock_fallback(self) -> None:
        raise SilentFallbackForbiddenError("SynthesizeBioProvider must not fall back to mock data")

    def _predict(self, request: TranscriptomicRequest) -> GenerationResult:
        self.validate_request(request)
        sdk = self._ensure_sdk()
        package_version = getattr(sdk, "__version__", None) or getattr(
            getattr(sdk, "version", None), "__version__", None
        )
        if package_version is None:
            try:
                from importlib.metadata import version

                package_version = version("pysynthbio")
            except Exception:  # noqa: BLE001
                package_version = "unknown"

        request_hash = hash_request(
            {
                "model_id": request.model_id,
                "kind": request.kind.value,
                "query": request.query,
                "request_metadata": request.request_metadata,
            }
        )

        started = time.monotonic()

        def _call() -> Any:
            # Official docs: predict_query(query, model_id=...). No other kwargs.
            return sdk.predict_query(
                copy.deepcopy(request.query),
                model_id=request.model_id,
            )

        try:
            raw = self._call_with_retries(lambda: self._run_with_timeout(_call))
        except (PermanentProviderError, RetryableProviderError, ValidationProviderError):
            raise
        except Exception as exc:  # noqa: BLE001
            raise self._classify(exc) from exc

        latency_ms = int((time.monotonic() - started) * 1000)
        normalized = self._normalize_result(
            request=request,
            raw=raw,
            request_hash=request_hash,
            package_version=str(package_version),
            latency_ms=latency_ms,
        )
        return normalized

    def _normalize_result(
        self,
        *,
        request: TranscriptomicRequest,
        raw: Any,
        request_hash: str,
        package_version: str,
        latency_ms: int,
    ) -> GenerationResult:
        immutable_raw = self._to_jsonable(raw)

        if request.kind == RequestKind.PREDICT_METADATA:
            if not isinstance(raw, list):
                raise ValidationProviderError(
                    "malformed metadata-prediction response: expected list"
                )
            metadata_rows = []
            for item in raw:
                if not isinstance(item, dict) or "metadata" not in item:
                    raise ValidationProviderError(
                        "malformed metadata-prediction item missing metadata"
                    )
                meta = dict(item["metadata"])
                meta["data_status"] = GenerationModeLabel.GENERATED.value
                meta["request_metadata"] = copy.deepcopy(request.request_metadata)
                metadata_rows.append(meta)
            gene_order = tuple(
                immutable_raw.get("gene_order", []) if isinstance(immutable_raw, dict) else ()
            )
            if request.expected_gene_order is not None:
                gene_order = request.expected_gene_order
            return GenerationResult(
                model_id=request.model_id,
                package_version=package_version,
                request_hash=request_hash,
                mode_label=GenerationModeLabel.GENERATED,
                evidence_kind="generated",
                sampling_strategy=None,
                seed=request.query.get("seed"),
                deterministic_latents=None,
                conditioning=None,
                gene_order=gene_order,
                metadata=metadata_rows,
                expression=[],
                raw_response={"predictions": immutable_raw}
                if not isinstance(immutable_raw, dict)
                else immutable_raw,
                request_metadata=copy.deepcopy(request.request_metadata),
                warning=(
                    "GENERATED model output from Synthesize Bio. "
                    "Not observed experimental data. Differential expression is not performed here."
                ),
                latency_ms=latency_ms,
            )

        if not isinstance(raw, dict):
            raise ValidationProviderError("malformed predict_query response: expected dict")
        if "metadata" not in raw or "expression" not in raw:
            raise ValidationProviderError(
                "malformed predict_query response: missing metadata/expression"
            )

        metadata_df = raw["metadata"]
        expression_df = raw["expression"]
        metadata_rows = self._df_to_records(metadata_df)
        expression_rows, gene_order = self._expression_to_matrix(expression_df)

        if "gene_order" in raw:
            response_order = raw["gene_order"]
            if isinstance(response_order, list):
                gene_order = tuple(str(g) for g in response_order)
            elif hasattr(response_order, "tolist"):
                gene_order = tuple(str(g) for g in response_order.tolist())

        if request.expected_gene_order is not None and gene_order:
            if tuple(request.expected_gene_order) != gene_order:
                raise ValidationProviderError(
                    "reference gene-order mismatch between request and response"
                )

        for row in metadata_rows:
            row["data_status"] = GenerationModeLabel.GENERATED.value
            row["evidence_kind"] = "generated"
            row["request_metadata"] = copy.deepcopy(request.request_metadata)

        conditioning = request.query.get("conditioning")
        return GenerationResult(
            model_id=request.model_id,
            package_version=package_version,
            request_hash=request_hash,
            mode_label=GenerationModeLabel.GENERATED,
            evidence_kind="generated",
            sampling_strategy=request.query.get("sampling_strategy"),
            seed=request.query.get("seed"),
            deterministic_latents=request.query.get("deterministic_latents"),
            conditioning=list(conditioning) if isinstance(conditioning, list) else None,
            gene_order=gene_order,
            metadata=metadata_rows,
            expression=expression_rows,
            raw_response=immutable_raw
            if isinstance(immutable_raw, dict)
            else {"raw": immutable_raw},
            request_metadata=copy.deepcopy(request.request_metadata),
            warning=(
                "GENERATED transcriptomic data from Synthesize Bio. "
                "Not observed experimental measurements."
            ),
            latency_ms=latency_ms,
        )

    def _df_to_records(self, frame: Any) -> list[dict[str, Any]]:
        if isinstance(frame, list):
            return [dict(x) for x in frame if isinstance(x, dict)]
        if hasattr(frame, "to_dict"):
            records = frame.to_dict(orient="records")
            return [dict(r) for r in records]
        raise ValidationProviderError("malformed metadata frame")

    def _expression_to_matrix(self, frame: Any) -> tuple[list[list[float]], tuple[str, ...]]:
        if isinstance(frame, list):
            rows = [[float(v) for v in row] for row in frame]
            return rows, tuple(f"G{i}" for i in range(1, (len(rows[0]) if rows else 0) + 1))
        if hasattr(frame, "values") and hasattr(frame, "columns"):
            values = frame.values
            rows = [[float(v) for v in row] for row in values]
            gene_order = tuple(str(c) for c in list(frame.columns))
            return rows, gene_order
        raise ValidationProviderError("malformed expression frame")

    def _to_jsonable(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, dict):
            return {str(k): self._to_jsonable(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._to_jsonable(v) for v in value]
        if hasattr(value, "to_dict"):
            try:
                return self._to_jsonable(value.to_dict(orient="split"))
            except TypeError:
                return self._to_jsonable(value.to_dict())
        if hasattr(value, "tolist"):
            return self._to_jsonable(value.tolist())
        return str(value)

    def _ensure_sdk(self) -> Any:
        if self._sdk is not None:
            return self._sdk
        try:
            import pysynthbio
        except ImportError as exc:
            raise PermanentProviderError(
                "pysynthbio is not installed; install optional extra "
                "`hss-scientific[synthesize]` for live mode"
            ) from exc
        self._sdk = pysynthbio
        return self._sdk

    def _configure_token(self) -> None:
        sdk = self._ensure_sdk()
        # Documented non-interactive auth; env SYNTHESIZE_API_KEY is also supported by SDK.
        if hasattr(sdk, "set_synthesize_token"):
            sdk.set_synthesize_token(token=self._api_key, use_keyring=False)

    def _run_with_timeout(self, fn: Callable[[], Any]) -> Any:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(fn)
            try:
                return future.result(timeout=self._timeout_seconds)
            except FuturesTimeoutError as exc:
                raise RetryableProviderError(
                    f"provider timeout after {self._timeout_seconds}s"
                ) from exc

    def _call_with_retries(self, fn: Callable[[], Any]) -> Any:
        attempts = self._max_retries + 1
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                return fn()
            except (PermanentProviderError, RetryableProviderError, ValidationProviderError) as exc:
                last = exc
                if not getattr(exc, "retryable", False) or attempt >= attempts - 1:
                    raise
                time.sleep(min(2**attempt, 8))
            except Exception as exc:  # noqa: BLE001
                classified = self._classify(exc)
                last = classified
                if not classified.retryable or attempt >= attempts - 1:
                    raise classified from exc
                time.sleep(min(2**attempt, 8))
        assert last is not None
        raise last

    def _classify(self, exc: Exception) -> PermanentProviderError | RetryableProviderError:
        if isinstance(exc, (PermanentProviderError, RetryableProviderError)):
            return exc
        name = type(exc).__name__
        message = str(exc)
        # Never include API key material in error messages.
        redacted = message.replace(self._api_key, "***")
        lower = redacted.lower()
        if "credential" in lower or "auth" in lower or "401" in lower or "403" in lower:
            return PermanentProviderError(f"invalid credentials or unauthorized: {redacted}")
        if "timeout" in lower or "timed out" in lower:
            return RetryableProviderError(f"provider timeout: {redacted}")
        if "429" in lower or "rate" in lower or "503" in lower or "502" in lower:
            return RetryableProviderError(f"retryable provider error: {redacted}")
        if name in {"ValidationError", "NotFoundError"}:
            return PermanentProviderError(f"{name}: {redacted}")
        if name in {"SynthesizeAPIError"} and ("5" in redacted[:20] or "retry" in lower):
            return RetryableProviderError(redacted)
        if isinstance(exc, (TimeoutError, ConnectionError)):
            return RetryableProviderError(redacted)
        return PermanentProviderError(f"{name}: {redacted}")
