"""Specialized scientific copilot agents — LLM orchestrator/writer, not calculator."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel

from hss_scientific.llm.critic_rules import ClaimInput, critique_claims, validate_evidence_ids_in_summary
from hss_scientific.llm.errors import AgentValidationError, PrivacyGuardError
from hss_scientific.llm.privacy import assert_no_raw_matrix, minimized_json, sanitize_untrusted_text
from hss_scientific.llm.prompts import (
    DECISION_REPORT,
    EVIDENCE_SUMMARIZER,
    PROTOCOL_PARSER,
    SAFETY_HYPOTHESIS,
    SCIENTIFIC_CRITIC,
)
from hss_scientific.llm.provider import LLMProvider
from hss_scientific.llm.schemas import (
    DecisionReportResult,
    EvidenceClaim,
    EvidenceSummaryResult,
    ProtocolParseResult,
    SafetyHypothesisResult,
    ScientificCriticResult,
)
from hss_scientific.llm.types import (
    ChatMessage,
    ClaimNatureLabel,
    ContributedArtifact,
    CriticVerdict,
    MessageRole,
    StructuredGenerationResult,
)

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Envelope around structured agent output + provenance."""

    agent_name: str
    prompt_version: str
    result: StructuredGenerationResult[Any]
    contributed_artifact_ids: tuple[str, ...]
    sanitization_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "prompt_version": self.prompt_version,
            "contributed_artifact_ids": list(self.contributed_artifact_ids),
            "sanitization_notes": list(self.sanitization_notes),
            "generation": self.result.to_dict(),
        }


def _messages(system: str, user: str) -> list[ChatMessage]:
    return [
        ChatMessage(role=MessageRole.SYSTEM, content=system),
        ChatMessage(role=MessageRole.USER, content=user),
    ]


def _guard_messages(messages: Sequence[ChatMessage], *, context: str) -> None:
    for msg in messages:
        assert_no_raw_matrix(msg.content, context=context)


class ProtocolParserAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def run(
        self,
        description: str,
        *,
        artifact_ids: Sequence[str] | None = None,
        request_id: str | None = None,
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AgentRunResult:
        assert_no_raw_matrix(description, context="protocol_parser.description")
        cleaned, notes = sanitize_untrusted_text(description)
        arts = tuple(artifact_ids or [])
        user = PROTOCOL_PARSER.render_user(
            artifact_ids=",".join(arts) if arts else "[]",
            description=cleaned,
        )
        messages = _messages(PROTOCOL_PARSER.system, user)
        _guard_messages(messages, context="protocol_parser")
        gen = self._provider.structured_generate(
            ProtocolParseResult,
            messages,
            prompt_version=PROTOCOL_PARSER.version,
            request_id=request_id or str(uuid.uuid4()),
            seed=seed,
            cancel_event=cancel_event,
            agent_name=PROTOCOL_PARSER.agent_name,
        )
        # Enforce no silent finalize of low-confidence mappings (schema + extra check)
        for mapping in gen.data.proposed_ontology_mappings:
            if mapping.finalized and mapping.confidence < 0.8:
                raise AgentValidationError(
                    f"protocol_parser attempted to finalize low-confidence mapping "
                    f"'{mapping.field_name}'"
                )
        return AgentRunResult(
            agent_name=PROTOCOL_PARSER.agent_name,
            prompt_version=PROTOCOL_PARSER.version,
            result=gen,
            contributed_artifact_ids=arts,
            sanitization_notes=tuple(notes),
        )


class EvidenceSummarizerAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def run(
        self,
        evidence_records: Sequence[Mapping[str, Any]],
        *,
        artifact_ids: Sequence[str] | None = None,
        request_id: str | None = None,
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AgentRunResult:
        assert_no_raw_matrix(evidence_records, context="evidence_summarizer.records")
        arts = tuple(artifact_ids or [])
        notes: list[str] = []
        sanitized: list[dict[str, Any]] = []
        allowed: list[str] = []
        for rec in evidence_records:
            eid = str(rec.get("evidence_id", ""))
            if eid:
                allowed.append(eid)
            text = str(rec.get("text", rec.get("summary", "")))
            clean, n = sanitize_untrusted_text(text)
            notes.extend(n)
            row = {**dict(rec), "text": clean}
            if "summary" in row:
                row["summary"] = clean
            sanitized.append(row)

        user = EVIDENCE_SUMMARIZER.render_user(
            allowed_evidence_ids=",".join(allowed) if allowed else "[]",
            artifact_ids=",".join(arts) if arts else "[]",
            evidence_json=minimized_json(sanitized),
        )
        messages = _messages(EVIDENCE_SUMMARIZER.system, user)
        _guard_messages(messages, context="evidence_summarizer")
        gen = self._provider.structured_generate(
            EvidenceSummaryResult,
            messages,
            prompt_version=EVIDENCE_SUMMARIZER.version,
            request_id=request_id or str(uuid.uuid4()),
            seed=seed,
            cancel_event=cancel_event,
            agent_name=EVIDENCE_SUMMARIZER.agent_name,
        )
        # Must NOT cite evidence not supplied
        for claim in gen.data.claims:
            unknown = validate_evidence_ids_in_summary(
                claim_evidence_ids=claim.evidence_ids,
                allowed_evidence_ids=allowed,
            )
            if unknown:
                raise AgentValidationError(
                    f"evidence_summarizer cited unknown evidence IDs: {unknown}"
                )
        return AgentRunResult(
            agent_name=EVIDENCE_SUMMARIZER.agent_name,
            prompt_version=EVIDENCE_SUMMARIZER.version,
            result=gen,
            contributed_artifact_ids=arts,
            sanitization_notes=tuple(notes),
        )


class SafetyHypothesisAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def run(
        self,
        aggregates: Mapping[str, Any],
        *,
        allowed_evidence_ids: Sequence[str],
        artifact_ids: Sequence[str] | None = None,
        request_id: str | None = None,
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AgentRunResult:
        assert_no_raw_matrix(aggregates, context="safety_hypothesis.aggregates")
        arts = tuple(artifact_ids or [])
        allowed = list(allowed_evidence_ids)
        user = SAFETY_HYPOTHESIS.render_user(
            allowed_evidence_ids=",".join(allowed) if allowed else "[]",
            artifact_ids=",".join(arts) if arts else "[]",
            aggregates_json=minimized_json(dict(aggregates)),
        )
        messages = _messages(SAFETY_HYPOTHESIS.system, user)
        _guard_messages(messages, context="safety_hypothesis_generator")
        gen = self._provider.structured_generate(
            SafetyHypothesisResult,
            messages,
            prompt_version=SAFETY_HYPOTHESIS.version,
            request_id=request_id or str(uuid.uuid4()),
            seed=seed,
            cancel_event=cancel_event,
            agent_name=SAFETY_HYPOTHESIS.agent_name,
        )
        for hyp in gen.data.hypotheses:
            unknown = validate_evidence_ids_in_summary(
                claim_evidence_ids=list(hyp.evidence_ids) + list(hyp.counterevidence_ids),
                allowed_evidence_ids=allowed,
            )
            if unknown:
                raise AgentValidationError(
                    f"safety_hypothesis_generator cited unknown evidence IDs: {unknown}"
                )
        return AgentRunResult(
            agent_name=SAFETY_HYPOTHESIS.agent_name,
            prompt_version=SAFETY_HYPOTHESIS.version,
            result=gen,
            contributed_artifact_ids=arts,
        )


class ScientificCriticAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def run(
        self,
        claims: Sequence[Mapping[str, Any]],
        *,
        allowed_evidence_ids: Sequence[str],
        context: Mapping[str, Any] | None = None,
        request_id: str | None = None,
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AgentRunResult:
        assert_no_raw_matrix(claims, context="scientific_critic.claims")
        assert_no_raw_matrix(context or {}, context="scientific_critic.context")
        allowed = list(allowed_evidence_ids)
        claim_inputs = [
            ClaimInput(
                claim_id=str(c["claim_id"]),
                statement=str(c["statement"]),
                evidence_ids=list(c.get("evidence_ids") or []),
                claim_nature=ClaimNatureLabel(str(c.get("claim_nature", "unknown"))),
                source_kinds=list(c.get("source_kinds") or []),
                from_enrichment_only=bool(c.get("from_enrichment_only", False)),
                has_supplied_statistics=bool(c.get("has_supplied_statistics", False)),
            )
            for c in claims
        ]
        user = SCIENTIFIC_CRITIC.render_user(
            allowed_evidence_ids=",".join(allowed) if allowed else "[]",
            claims_json=minimized_json(list(claims)),
            context_json=minimized_json(dict(context or {})),
        )
        messages = _messages(SCIENTIFIC_CRITIC.system, user)
        _guard_messages(messages, context="scientific_critic")
        llm_gen = self._provider.structured_generate(
            ScientificCriticResult,
            messages,
            prompt_version=SCIENTIFIC_CRITIC.version,
            request_id=request_id or str(uuid.uuid4()),
            seed=seed,
            cancel_event=cancel_event,
            agent_name=SCIENTIFIC_CRITIC.agent_name,
        )
        # Deterministic rules are authoritative
        ruled = critique_claims(claim_inputs, allowed_evidence_ids=allowed, llm_result=llm_gen.data)
        # Replace LLM soft result with ruled result but keep generation metadata
        merged = StructuredGenerationResult(
            data=ruled,
            request_id=llm_gen.request_id,
            prompt_version=llm_gen.prompt_version,
            model=llm_gen.model,
            token_usage=llm_gen.token_usage,
            latency_ms=llm_gen.latency_ms,
            timestamp_utc=llm_gen.timestamp_utc,
            seed=llm_gen.seed,
            warning=llm_gen.warning,
            raw_response_redacted={
                **llm_gen.raw_response_redacted,
                "rules_engine": "critic_rules@v1",
                "llm_advisory_applied": True,
            },
        )
        return AgentRunResult(
            agent_name=SCIENTIFIC_CRITIC.agent_name,
            prompt_version=SCIENTIFIC_CRITIC.version,
            result=merged,
            contributed_artifact_ids=(),
        )


class DecisionReportAgent:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def run(
        self,
        *,
        critic_result: ScientificCriticResult,
        claims_by_id: Mapping[str, Mapping[str, Any]],
        artifact_ids: Sequence[str] | None = None,
        request_id: str | None = None,
        seed: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AgentRunResult:
        arts = tuple(artifact_ids or [])
        approved_ids = list(critic_result.approved_claim_ids)
        approved_claims = [
            dict(claims_by_id[cid]) for cid in approved_ids if cid in claims_by_id
        ]
        # Only critic-approved claims may enter the prompt
        rejected = [
            d.claim_id
            for d in critic_result.claim_decisions
            if d.verdict != CriticVerdict.APPROVE
        ]
        user = DECISION_REPORT.render_user(
            approved_claim_ids=",".join(approved_ids) if approved_ids else "[]",
            approved_claims_json=minimized_json(approved_claims),
            artifact_ids=",".join(arts) if arts else "[]",
        )
        messages = _messages(DECISION_REPORT.system, user)
        _guard_messages(messages, context="decision_report_writer")
        gen = self._provider.structured_generate(
            DecisionReportResult,
            messages,
            prompt_version=DECISION_REPORT.version,
            request_id=request_id or str(uuid.uuid4()),
            seed=seed,
            cancel_event=cancel_event,
            agent_name=DECISION_REPORT.agent_name,
        )
        # Hard post-filter: drop any claim IDs not approved
        data = gen.data
        illegal = [cid for cid in data.approved_claim_ids if cid not in set(approved_ids)]
        for section in data.sections:
            illegal.extend(
                cid for cid in section.supporting_claim_ids if cid not in set(approved_ids)
            )
        if illegal:
            raise AgentValidationError(
                f"decision_report_writer included non-approved claim IDs: {sorted(set(illegal))}"
            )
        filtered = data.model_copy(
            update={
                "approved_claim_ids": approved_ids,
                "omitted_unapproved_claim_ids": sorted(set(rejected)),
                "contributed_artifacts": [
                    ContributedArtifact(
                        artifact_id=aid,
                        artifact_kind="internal",
                        role="report_input",
                    )
                    for aid in arts
                ],
            }
        )
        merged = StructuredGenerationResult(
            data=filtered,
            request_id=gen.request_id,
            prompt_version=gen.prompt_version,
            model=gen.model,
            token_usage=gen.token_usage,
            latency_ms=gen.latency_ms,
            timestamp_utc=gen.timestamp_utc,
            seed=gen.seed,
            warning=gen.warning,
            raw_response_redacted=gen.raw_response_redacted,
        )
        return AgentRunResult(
            agent_name=DECISION_REPORT.agent_name,
            prompt_version=DECISION_REPORT.version,
            result=merged,
            contributed_artifact_ids=arts,
        )


def build_evidence_claims_for_critic(
    summary: EvidenceSummaryResult,
) -> list[dict[str, Any]]:
    """Convert summarizer claims into critic claim dicts."""
    out: list[dict[str, Any]] = []
    for c in summary.claims:
        assert isinstance(c, EvidenceClaim)
        out.append(
            {
                "claim_id": c.claim_id,
                "statement": c.statement,
                "evidence_ids": list(c.evidence_ids),
                "claim_nature": c.claim_nature.value,
            }
        )
    return out


# Re-export for callers that want a single import surface.
__all__ = [
    "AgentRunResult",
    "DecisionReportAgent",
    "EvidenceSummarizerAgent",
    "PrivacyGuardError",
    "ProtocolParserAgent",
    "SafetyHypothesisAgent",
    "ScientificCriticAgent",
    "build_evidence_claims_for_critic",
]
