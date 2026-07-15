"""Contract tests for LLMProvider mock, factory, and OpenAI-compatible adapter."""

from __future__ import annotations

import threading
from typing import Any

import pytest

from hss_scientific.llm import (
    CredentialsMissingError,
    LLMDisabledError,
    MalformedProviderResponseError,
    MockLLMProvider,
    OpenAICompatibleLLMProvider,
    StructuredOutputError,
    TimeoutLLMError,
    create_llm_provider,
)
from hss_scientific.llm.prompts import PROTOCOL_PARSER
from hss_scientific.llm.schemas import ProtocolParseResult
from hss_scientific.llm.types import ChatMessage, MessageRole


def _protocol_messages() -> list[ChatMessage]:
    return [
        ChatMessage(role=MessageRole.SYSTEM, content=PROTOCOL_PARSER.system),
        ChatMessage(
            role=MessageRole.USER,
            content=PROTOCOL_PARSER.render_user(
                artifact_ids="art-1",
                description="Human liver bulk RNA-seq after compound X",
            ),
        ),
    ]


def test_mock_deterministic_for_fixed_seed() -> None:
    provider = MockLLMProvider(seed=7)
    a = provider.structured_generate(
        ProtocolParseResult,
        _protocol_messages(),
        prompt_version=PROTOCOL_PARSER.version,
        agent_name="protocol_parser",
        seed=7,
    )
    b = provider.structured_generate(
        ProtocolParseResult,
        _protocol_messages(),
        prompt_version=PROTOCOL_PARSER.version,
        agent_name="protocol_parser",
        seed=7,
    )
    assert a.data.model_dump() == b.data.model_dump()
    assert a.model.mode_label == "mock"
    assert a.warning is not None
    assert "NOT a production AI" in a.warning.upper() or "not a production AI" in a.warning
    assert a.prompt_version == PROTOCOL_PARSER.version
    assert a.request_id
    assert a.token_usage.total_tokens > 0


def test_mock_never_claims_production() -> None:
    provider = MockLLMProvider()
    result = provider.structured_generate(
        ProtocolParseResult,
        _protocol_messages(),
        prompt_version=PROTOCOL_PARSER.version,
        agent_name="protocol_parser",
    )
    assert result.model.provider_name == "MockLLMProvider"
    assert "MOCK" in (result.warning or "")


def test_factory_disabled_by_default_path() -> None:
    disabled = create_llm_provider(enabled=False, mode="mock")
    assert disabled.active_mode() == "disabled"
    with pytest.raises(LLMDisabledError):
        disabled.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
        )


def test_factory_mock_must_be_explicit() -> None:
    mock = create_llm_provider(enabled=True, mode="mock", mock_seed=1)
    assert mock.active_mode() == "mock"


def test_factory_live_fails_closed_without_credentials() -> None:
    with pytest.raises(CredentialsMissingError):
        create_llm_provider(enabled=True, mode="live", api_key=None)


def test_live_provider_refuses_silent_mock_fallback() -> None:
    provider = OpenAICompatibleLLMProvider(api_key="test-key")
    with pytest.raises(Exception) as exc:
        provider.refuse_mock_fallback()
    assert "refuse" in str(exc.value).lower() or "fallback" in str(exc.value).lower()


def test_malformed_provider_response() -> None:
    provider = MockLLMProvider(malformed_json=True)
    with pytest.raises(MalformedProviderResponseError):
        provider.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
            agent_name="protocol_parser",
        )


def test_structured_output_failure() -> None:
    provider = MockLLMProvider(invalid_schema_payload=True)
    with pytest.raises(StructuredOutputError):
        provider.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
            agent_name="protocol_parser",
        )


def test_timeout() -> None:
    provider = MockLLMProvider(force_timeout=True, timeout_seconds=0.01)
    with pytest.raises(TimeoutLLMError):
        provider.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
            agent_name="protocol_parser",
            timeout_seconds=0.01,
        )


def test_cancellation() -> None:
    provider = MockLLMProvider()
    ev = threading.Event()
    ev.set()
    from hss_scientific.llm import CancelledLLMError

    with pytest.raises(CancelledLLMError):
        provider.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
            agent_name="protocol_parser",
            cancel_event=ev,
        )


def test_openai_compatible_parses_injected_http_client() -> None:
    class _Client:
        def post_chat(
            self, body: dict[str, Any], *, timeout: float, request_id: str
        ) -> dict[str, Any]:
            del body, timeout, request_id
            payload = {
                "draft": {
                    "title": "from-live",
                    "assay_type": "bulk_rna_seq",
                    "endpoints": [],
                    "notes": [],
                },
                "unresolved_fields": [],
                "proposed_ontology_mappings": [],
                "ambiguities": [],
                "overall_confidence": "medium",
                "warnings": [],
                "contributed_artifact_ids": [],
            }
            import json

            return {
                "id": "chatcmpl-test",
                "model": "gpt-4o-mini",
                "choices": [{"message": {"content": json.dumps(payload)}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            }

    provider = OpenAICompatibleLLMProvider(api_key="k", http_client=_Client())
    result = provider.structured_generate(
        ProtocolParseResult,
        _protocol_messages(),
        prompt_version=PROTOCOL_PARSER.version,
        agent_name="protocol_parser",
    )
    assert result.data.draft.title == "from-live"
    assert result.model.mode_label == "live"
    assert result.token_usage.total_tokens == 30


def test_openai_compatible_malformed_content() -> None:
    class _Bad:
        def post_chat(
            self, body: dict[str, Any], *, timeout: float, request_id: str
        ) -> dict[str, Any]:
            del body, timeout, request_id
            return {"choices": [{"message": {"content": "not-json{"}}]}

    provider = OpenAICompatibleLLMProvider(api_key="k", http_client=_Bad())
    with pytest.raises(MalformedProviderResponseError):
        provider.structured_generate(
            ProtocolParseResult,
            _protocol_messages(),
            prompt_version=PROTOCOL_PARSER.version,
            agent_name="protocol_parser",
        )
