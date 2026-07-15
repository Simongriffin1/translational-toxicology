"""Contract tests for transcriptomic generation providers."""

from __future__ import annotations

from typing import Any

import pytest

from hss_scientific.transcriptomic import (
    GenerationModeLabel,
    MockTranscriptomicGenerationProvider,
    RequestKind,
    SynthesizeBioProvider,
    TranscriptomicRequest,
    create_transcriptomic_provider,
)
from hss_scientific.transcriptomic.errors import (
    CredentialsMissingError,
    PermanentProviderError,
    RetryableProviderError,
    SilentFallbackForbiddenError,
    UnsupportedRequestError,
    ValidationProviderError,
)
from hss_scientific.transcriptomic.fixtures import MOCK_GENE_ORDER


def _baseline_request(**overrides: Any) -> TranscriptomicRequest:
    query = {
        "sampling_strategy": "mean estimation",
        "inputs": [
            {
                "metadata": {
                    "sex": "female",
                    "sample_type": "primary tissue",
                    "tissue_ontology_id": "UBERON:0002107",
                },
                "num_samples": 2,
            }
        ],
        "deterministic_latents": True,
        "seed": 42,
    }
    query.update(overrides.pop("query_updates", {}))
    return TranscriptomicRequest(
        model_id="gem-1-bulk",
        kind=RequestKind.BASELINE,
        query=query,
        request_metadata={"study_tag": "unit-test"},
        **overrides,
    )


def test_mock_is_deterministic_and_labeled() -> None:
    provider = MockTranscriptomicGenerationProvider()
    req = _baseline_request()
    a = provider.generate_baseline(req)
    b = provider.generate_baseline(req)
    assert a.expression == b.expression
    assert a.mode_label == GenerationModeLabel.MOCK
    assert a.evidence_kind == "generated"
    assert "NOT a Synthesize Bio" in a.warning
    assert a.metadata[0]["request_metadata"]["study_tag"] == "unit-test"
    assert a.gene_order == MOCK_GENE_ORDER
    assert a.sampling_strategy == "mean estimation"
    assert a.seed == 42
    assert a.deterministic_latents is True


def test_mock_configurable_failure() -> None:
    provider = MockTranscriptomicGenerationProvider(fail_times=1)
    with pytest.raises(PermanentProviderError):
        provider.generate_baseline(_baseline_request())
    result = provider.generate_baseline(_baseline_request())
    assert result.mode_label == GenerationModeLabel.MOCK


def test_reference_gene_order_mismatch() -> None:
    provider = MockTranscriptomicGenerationProvider()
    counts = [1] * (len(MOCK_GENE_ORDER) - 1)
    req = TranscriptomicRequest(
        model_id="gem-1-bulk_reference-conditioning",
        kind=RequestKind.REFERENCE_CONDITIONED,
        query={
            "sampling_strategy": "mean estimation",
            "conditioning": ["biological", "technical"],
            "inputs": [
                {
                    "counts": counts,
                    "metadata": {"perturbation_type": "compound"},
                    "num_samples": 1,
                }
            ],
            "seed": 1,
        },
        expected_gene_order=MOCK_GENE_ORDER,
        expected_counts_length=len(MOCK_GENE_ORDER),
    )
    with pytest.raises(
        ValidationProviderError, match="(gene-order mismatch|length .* != expected)"
    ):
        provider.generate_reference_conditioned(req)


def test_unsupported_request() -> None:
    provider = MockTranscriptomicGenerationProvider()
    req = TranscriptomicRequest(
        model_id="gem-1-bulk",
        kind=RequestKind.REFERENCE_CONDITIONED,
        query={"sampling_strategy": "mean estimation", "inputs": [{"counts": [1] * 8}]},
    )
    with pytest.raises(UnsupportedRequestError):
        provider.validate_request(req)


def test_factory_disabled_and_mock_explicit() -> None:
    disabled = create_transcriptomic_provider(enabled=False, mode="mock")
    assert disabled.active_mode() == "disabled"
    with pytest.raises(PermanentProviderError):
        disabled.list_models()
    mock = create_transcriptomic_provider(enabled=True, mode="mock")
    assert mock.active_mode() == "mock"


def test_live_fail_closed_without_credentials() -> None:
    with pytest.raises(CredentialsMissingError):
        create_transcriptomic_provider(enabled=True, mode="live", api_key=None)


def test_no_silent_mock_fallback_on_live_provider() -> None:
    sdk = _FakeSdk()
    provider = SynthesizeBioProvider(api_key="test-key-not-real", sdk=sdk)
    with pytest.raises(SilentFallbackForbiddenError):
        provider.refuse_mock_fallback()


def test_malformed_response() -> None:
    class BadSdk:
        __version__ = "0.0-test"

        def set_synthesize_token(self, **kwargs: Any) -> None:
            return None

        def predict_query(self, query: dict[str, Any], model_id: str, **kwargs: Any) -> Any:
            return {"unexpected": True}

    provider = SynthesizeBioProvider(api_key="k", sdk=BadSdk())
    with pytest.raises(ValidationProviderError, match="malformed"):
        provider.generate_baseline(_baseline_request())


def test_invalid_credentials_classified() -> None:
    class AuthSdk:
        __version__ = "0.0-test"

        def set_synthesize_token(self, **kwargs: Any) -> None:
            return None

        def predict_query(self, query: dict[str, Any], model_id: str, **kwargs: Any) -> Any:
            raise RuntimeError("401 unauthorized auth failed")

    provider = SynthesizeBioProvider(api_key="secret-key-value", sdk=AuthSdk(), max_retries=0)
    with pytest.raises(PermanentProviderError, match="invalid credentials") as exc:
        provider.generate_baseline(_baseline_request())
    assert "secret-key-value" not in str(exc.value)


def test_retryable_then_success() -> None:
    class FlakySdk:
        __version__ = "0.0-test"
        calls = 0

        def set_synthesize_token(self, **kwargs: Any) -> None:
            return None

        def predict_query(self, query: dict[str, Any], model_id: str, **kwargs: Any) -> Any:
            FlakySdk.calls += 1
            if FlakySdk.calls == 1:
                raise TimeoutError("timed out")
            return {
                "metadata": [{"sample_id": "s1"}],
                "expression": [[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]],
                "gene_order": list(MOCK_GENE_ORDER),
            }

    FlakySdk.calls = 0
    provider = SynthesizeBioProvider(api_key="k", sdk=FlakySdk(), max_retries=2)
    result = provider.generate_baseline(_baseline_request())
    assert result.mode_label == GenerationModeLabel.GENERATED
    assert FlakySdk.calls == 2


def test_timeout_classified_retryable() -> None:
    class TimeoutSdk:
        __version__ = "0.0-test"

        def set_synthesize_token(self, **kwargs: Any) -> None:
            return None

        def predict_query(self, query: dict[str, Any], model_id: str, **kwargs: Any) -> Any:
            raise TimeoutError("provider timed out")

    provider = SynthesizeBioProvider(api_key="k", sdk=TimeoutSdk(), max_retries=0)
    with pytest.raises(RetryableProviderError):
        provider.generate_baseline(_baseline_request())


def test_missing_model_capabilities() -> None:
    provider = MockTranscriptomicGenerationProvider()
    with pytest.raises(UnsupportedRequestError):
        provider.get_model_capabilities("not-a-real-model")


def test_live_preserves_seed_conditioning_strategy() -> None:
    captured: dict[str, Any] = {}

    class CaptureSdk:
        __version__ = "9.9.9"

        def set_synthesize_token(self, **kwargs: Any) -> None:
            return None

        def predict_query(self, query: dict[str, Any], model_id: str, **kwargs: Any) -> Any:
            captured["query"] = query
            return {
                "metadata": [{}],
                "expression": [[float(i) for i in range(1, 9)]],
                "gene_order": list(MOCK_GENE_ORDER),
            }

    provider = SynthesizeBioProvider(api_key="k", sdk=CaptureSdk())
    req = TranscriptomicRequest(
        model_id="gem-1-bulk_reference-conditioning",
        kind=RequestKind.REFERENCE_CONDITIONED,
        query={
            "sampling_strategy": "sample generation",
            "conditioning": ["biological", "technical"],
            "deterministic_latents": True,
            "seed": 99,
            "fixed_total_count": True,
            "total_count": 1_000_000,
            "inputs": [
                {
                    "counts": list(range(1, 9)),
                    "metadata": {"perturbation_type": "compound"},
                    "num_samples": 1,
                }
            ],
        },
        expected_gene_order=MOCK_GENE_ORDER,
        expected_counts_length=8,
    )
    result = provider.generate_reference_conditioned(req)
    assert captured["query"]["sampling_strategy"] == "sample generation"
    assert captured["query"]["conditioning"] == ["biological", "technical"]
    assert captured["query"]["deterministic_latents"] is True
    assert captured["query"]["seed"] == 99
    assert result.conditioning == ["biological", "technical"]
    assert result.seed == 99
    assert result.package_version == "9.9.9"
    assert result.request_hash


class _FakeSdk:
    def set_synthesize_token(self, **kwargs: Any) -> None:
        return None

    def list_models(self) -> list[str]:
        return ["gem-1-bulk"]
