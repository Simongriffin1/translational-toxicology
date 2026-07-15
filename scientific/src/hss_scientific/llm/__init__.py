"""AI Scientific Copilot — LLM orchestrator/writer, never a scientific calculator."""

from hss_scientific.llm.agents import (
    AgentRunResult,
    DecisionReportAgent,
    EvidenceSummarizerAgent,
    ProtocolParserAgent,
    SafetyHypothesisAgent,
    ScientificCriticAgent,
)
from hss_scientific.llm.critic_rules import ClaimInput, critique_claims
from hss_scientific.llm.errors import (
    AgentValidationError,
    CancelledLLMError,
    CredentialsMissingError,
    LLMDisabledError,
    LLMError,
    MalformedProviderResponseError,
    PrivacyGuardError,
    StructuredOutputError,
    TimeoutLLMError,
)
from hss_scientific.llm.factory import create_llm_provider, resolve_llm_api_key
from hss_scientific.llm.mock import MockLLMProvider
from hss_scientific.llm.openai_compatible import OpenAICompatibleLLMProvider
from hss_scientific.llm.privacy import assert_no_raw_matrix, contains_raw_matrix_payload
from hss_scientific.llm.prompts import GOLDEN_PROMPT_VERSIONS
from hss_scientific.llm.provider import LLMProvider
from hss_scientific.llm.types import LLMMode

__all__ = [
    "AgentRunResult",
    "AgentValidationError",
    "CancelledLLMError",
    "ClaimInput",
    "CredentialsMissingError",
    "DecisionReportAgent",
    "EvidenceSummarizerAgent",
    "GOLDEN_PROMPT_VERSIONS",
    "LLMDisabledError",
    "LLMError",
    "LLMMode",
    "LLMProvider",
    "MalformedProviderResponseError",
    "MockLLMProvider",
    "OpenAICompatibleLLMProvider",
    "PrivacyGuardError",
    "ProtocolParserAgent",
    "SafetyHypothesisAgent",
    "ScientificCriticAgent",
    "StructuredOutputError",
    "TimeoutLLMError",
    "assert_no_raw_matrix",
    "contains_raw_matrix_payload",
    "create_llm_provider",
    "critique_claims",
    "resolve_llm_api_key",
]
