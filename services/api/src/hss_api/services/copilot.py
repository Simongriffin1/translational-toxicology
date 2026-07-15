"""Thin service wiring for AI scientific copilot agents."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from hss_scientific.llm import (
    DecisionReportAgent,
    EvidenceSummarizerAgent,
    ProtocolParserAgent,
    SafetyHypothesisAgent,
    ScientificCriticAgent,
    create_llm_provider,
)
from hss_scientific.llm.schemas import ScientificCriticResult

from hss_api.config import Settings, get_settings


@lru_cache
def get_llm_provider_cached() -> Any:
    settings = get_settings()
    return _build_provider(settings)


def clear_llm_provider_cache() -> None:
    get_llm_provider_cached.cache_clear()


def _build_provider(settings: Settings) -> Any:
    return create_llm_provider(
        enabled=settings.llm_enabled,
        mode=settings.llm_mode,
        api_key=settings.resolved_llm_api_key(),
        base_url=settings.llm_base_url,
        model_name=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        mock_seed=settings.llm_mock_seed,
    )


def run_protocol_parser(
    description: str,
    *,
    artifact_ids: list[str],
    request_id: str,
) -> dict[str, Any]:
    agent = ProtocolParserAgent(get_llm_provider_cached())
    result = agent.run(description, artifact_ids=artifact_ids, request_id=request_id)
    return result.to_dict()


def run_evidence_summarizer(
    evidence_records: list[dict[str, Any]],
    *,
    artifact_ids: list[str],
    request_id: str,
) -> dict[str, Any]:
    agent = EvidenceSummarizerAgent(get_llm_provider_cached())
    result = agent.run(evidence_records, artifact_ids=artifact_ids, request_id=request_id)
    return result.to_dict()


def run_safety_hypothesis(
    aggregates: dict[str, Any],
    *,
    allowed_evidence_ids: list[str],
    artifact_ids: list[str],
    request_id: str,
) -> dict[str, Any]:
    agent = SafetyHypothesisAgent(get_llm_provider_cached())
    result = agent.run(
        aggregates,
        allowed_evidence_ids=allowed_evidence_ids,
        artifact_ids=artifact_ids,
        request_id=request_id,
    )
    return result.to_dict()


def run_scientific_critic(
    claims: list[dict[str, Any]],
    *,
    allowed_evidence_ids: list[str],
    context: dict[str, Any],
    request_id: str,
) -> dict[str, Any]:
    agent = ScientificCriticAgent(get_llm_provider_cached())
    result = agent.run(
        claims,
        allowed_evidence_ids=allowed_evidence_ids,
        context=context,
        request_id=request_id,
    )
    return result.to_dict()


def run_decision_report(
    *,
    critic: dict[str, Any],
    claims_by_id: dict[str, dict[str, Any]],
    artifact_ids: list[str],
    request_id: str,
) -> dict[str, Any]:
    critic_result = ScientificCriticResult.model_validate(critic)
    agent = DecisionReportAgent(get_llm_provider_cached())
    result = agent.run(
        critic_result=critic_result,
        claims_by_id=claims_by_id,
        artifact_ids=artifact_ids,
        request_id=request_id,
    )
    return result.to_dict()
