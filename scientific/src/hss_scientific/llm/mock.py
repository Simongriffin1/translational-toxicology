"""Deterministic MockLLMProvider — NEVER production AI."""

from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from collections.abc import Sequence
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from hss_scientific.llm.errors import (
    CancelledLLMError,
    MalformedProviderResponseError,
    StructuredOutputError,
    TimeoutLLMError,
)
from hss_scientific.llm.provider import LLMProvider
from hss_scientific.llm.schemas import (
    CriticClaimDecision,
    CriticIssue,
    DecisionReportResult,
    DecisionReportSection,
    EvidenceClaim,
    EvidenceSummaryResult,
    ProtocolDraft,
    ProtocolParseResult,
    SafetyHypothesis,
    SafetyHypothesisResult,
    ScientificCriticResult,
)
from hss_scientific.llm.types import (
    AgreementStatus,
    ChatMessage,
    ClaimNatureLabel,
    ConfidenceCategory,
    CriticVerdict,
    ModelMetadata,
    OntologyMappingProposal,
    StructuredGenerationResult,
    TokenUsage,
    UnresolvedField,
    utc_now_iso,
)

T = TypeVar("T", bound=BaseModel)

PROVIDER_VERSION = "mock-llm-1.0.0"


class MockLLMProvider(LLMProvider):
    """Fixture LLM with fixed-seed determinism. Always labeled MOCK."""

    def __init__(
        self,
        *,
        seed: int = 0,
        delay_seconds: float = 0.0,
        fail_times: int = 0,
        timeout_seconds: float = 30.0,
        malformed_json: bool = False,
        invalid_schema_payload: bool = False,
        force_timeout: bool = False,
        canned: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self._seed = seed
        self._delay_seconds = delay_seconds
        self._remaining_failures = fail_times
        self._timeout_seconds = timeout_seconds
        self._malformed_json = malformed_json
        self._invalid_schema_payload = invalid_schema_payload
        self._force_timeout = force_timeout
        self._canned = canned or {}

    def active_mode(self) -> str:
        return "mock"

    def model_metadata(self) -> ModelMetadata:
        return ModelMetadata(
            provider_name="MockLLMProvider",
            model_name="mock-deterministic",
            provider_version=PROVIDER_VERSION,
            mode_label="mock",
        )

    def structured_generate(
        self,
        schema: type[T],
        messages: Sequence[ChatMessage],
        *,
        prompt_version: str,
        request_id: str | None = None,
        timeout_seconds: float | None = None,
        cancel_event: threading.Event | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
        agent_name: str | None = None,
    ) -> StructuredGenerationResult[T]:
        del temperature  # mock ignores sampling; seed drives determinism
        effective_seed = self._seed if seed is None else seed
        rid = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        limit = self._timeout_seconds if timeout_seconds is None else timeout_seconds

        if cancel_event is not None and cancel_event.is_set():
            raise CancelledLLMError("generation cancelled before start")

        if self._force_timeout or (self._delay_seconds > limit):
            raise TimeoutLLMError(f"mock LLM exceeded timeout of {limit}s")

        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)

        if cancel_event is not None and cancel_event.is_set():
            raise CancelledLLMError("generation cancelled")

        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise MalformedProviderResponseError("configured mock provider failure")

        if self._malformed_json:
            raise MalformedProviderResponseError("mock malformed JSON response")

        agent_key = agent_name or schema.__name__
        if agent_key in self._canned:
            payload = dict(self._canned[agent_key])
        else:
            payload = self._default_payload(schema, messages, agent_name, effective_seed)

        if self._invalid_schema_payload:
            payload = {"not_a_valid_schema_field": True}

        try:
            data = schema.model_validate(payload)
        except ValidationError as exc:
            raise StructuredOutputError(f"mock output failed schema validation: {exc}") from exc

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        content_hash = hashlib.sha256(
            json.dumps([m.to_dict() for m in messages], sort_keys=True).encode()
        ).hexdigest()[:16]
        prompt_tokens = max(1, sum(len(m.content) for m in messages) // 4)
        completion_tokens = max(1, len(json.dumps(payload)) // 4)

        return StructuredGenerationResult(
            data=data,
            request_id=rid,
            prompt_version=prompt_version,
            model=self.model_metadata(),
            token_usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
            latency_ms=elapsed_ms,
            timestamp_utc=utc_now_iso(),
            seed=effective_seed,
            warning=(
                "MOCK LLM output from MockLLMProvider — not a production AI response. "
                "Deterministic fixture for tests and local development."
            ),
            raw_response_redacted={
                "provider": "mock",
                "agent": agent_key,
                "content_hash": content_hash,
                "status": "MOCK",
            },
        )

    def _default_payload(
        self,
        schema: type[BaseModel],
        messages: Sequence[ChatMessage],
        agent_name: str | None,
        seed: int,
    ) -> dict[str, Any]:
        user_text = "\n".join(m.content for m in messages if m.role.value == "user")
        name = agent_name or schema.__name__

        if schema is ProtocolParseResult or name == "protocol_parser":
            low_conf = 0.4 + (seed % 10) / 100.0
            return ProtocolParseResult(
                draft=ProtocolDraft(
                    title="Draft liver transcriptomic assay",
                    assay_type="bulk_rna_seq",
                    tissue="liver",
                    species="human",
                    perturbation_summary="compound treatment",
                    endpoints=["transcriptional response"],
                ),
                unresolved_fields=[
                    UnresolvedField(
                        field_name="dose",
                        reason="dose not specified in text",
                        suggested_follow_up="Confirm dose unit and amount",
                    )
                ],
                proposed_ontology_mappings=[
                    OntologyMappingProposal(
                        field_name="tissue",
                        raw_text="liver",
                        proposed_ontology_id="UBERON:0002107",
                        proposed_label="liver",
                        confidence=0.95,
                        finalized=True,
                    ),
                    OntologyMappingProposal(
                        field_name="cell_type",
                        raw_text="hepatocyte-like",
                        proposed_ontology_id=None,
                        confidence=low_conf,
                        finalized=True,  # schema validator will un-finalize
                        note="ambiguous phrasing",
                    ),
                ],
                ambiguities=[],
                overall_confidence=ConfidenceCategory.MEDIUM,
                warnings=["MOCK parser draft — not production AI"],
                contributed_artifact_ids=_extract_list(user_text, "artifact_ids"),
            ).model_dump(mode="json")

        if schema is EvidenceSummaryResult or name == "evidence_summarizer":
            allowed = _extract_list(user_text, "allowed_evidence_ids")
            claims: list[EvidenceClaim] = []
            if allowed:
                claims.append(
                    EvidenceClaim(
                        claim_id=f"c-{seed}-1",
                        statement="Supplied evidence supports a molecular transcriptional change hypothesis.",
                        evidence_ids=[allowed[0]],
                        claim_nature=ClaimNatureLabel.OBSERVED,
                        support_strength=ConfidenceCategory.MEDIUM,
                    )
                )
            return EvidenceSummaryResult(
                claims=claims,
                agreement_status=(
                    AgreementStatus.INSUFFICIENT_EVIDENCE
                    if not allowed
                    else AgreementStatus.PARTIAL
                ),
                contradictions=[],
                limitations=["Summary limited to supplied evidence IDs only."],
                contributed_artifact_ids=_extract_list(user_text, "artifact_ids"),
                warnings=["MOCK evidence summary — not production AI"],
            ).model_dump(mode="json")

        if schema is SafetyHypothesisResult or name == "safety_hypothesis_generator":
            allowed = _extract_list(user_text, "allowed_evidence_ids")
            hyp = SafetyHypothesis(
                hypothesis_id=f"h-{seed}-1",
                statement=(
                    "Liver transcriptional patterns may warrant follow-up molecular "
                    "experiments; not a toxicity determination."
                ),
                evidence_ids=allowed[:2],
                counterevidence_ids=allowed[2:3],
                confidence=ConfidenceCategory.LOW,
                required_validation=["orthogonal in vitro assay", "dose-response"],
                alternatives=["technical batch effect", "non-specific stress response"],
                claim_nature=ClaimNatureLabel.INFERRED,
            )
            return SafetyHypothesisResult(
                hypotheses=[hyp],
                input_artifact_ids=_extract_list(user_text, "artifact_ids"),
                warnings=["MOCK hypotheses — not production AI"],
            ).model_dump(mode="json")

        if schema is ScientificCriticResult or name == "scientific_critic":
            # Mock returns a soft approve; deterministic CriticRulesEngine layers hard checks.
            return ScientificCriticResult(
                overall_verdict=CriticVerdict.FLAG,
                claim_decisions=[
                    CriticClaimDecision(
                        claim_id="placeholder",
                        verdict=CriticVerdict.FLAG,
                        statement="mock critic placeholder",
                        evidence_ids=[],
                        issues=["mock_requires_rules_engine"],
                    )
                ],
                issues=[
                    CriticIssue(
                        code="mock_placeholder",
                        severity=CriticVerdict.FLAG,
                        message="Mock critic defers to deterministic rules engine",
                    )
                ],
                approved_claim_ids=[],
                warnings=["MOCK critic — not production AI; apply CriticRulesEngine"],
            ).model_dump(mode="json")

        if schema is DecisionReportResult or name == "decision_report_writer":
            approved = _extract_list(user_text, "approved_claim_ids")
            return DecisionReportResult(
                title="Research decision-support draft",
                executive_summary=(
                    "Summary limited to critic-approved molecular hypotheses. "
                    "Not a clinical safety determination."
                ),
                sections=[
                    DecisionReportSection(
                        heading="Approved findings",
                        body="Report covers only critic-approved claims.",
                        supporting_claim_ids=approved,
                    )
                ],
                approved_claim_ids=approved,
                omitted_unapproved_claim_ids=[],
                limitations=["Derived from mock LLM; experimental validation required."],
                warnings=["MOCK decision report — not production AI"],
            ).model_dump(mode="json")

        # Generic empty object attempt
        try:
            return schema.model_validate({}).model_dump(mode="json")
        except ValidationError as exc:
            raise StructuredOutputError(
                f"no mock payload for schema {schema.__name__}: {exc}"
            ) from exc


def _extract_list(text: str, key: str) -> list[str]:
    """Parse 'key=a,b,c' or 'key=[]' style lines from rendered user prompts."""
    for line in text.splitlines():
        if line.startswith(f"{key}="):
            raw = line.split("=", 1)[1].strip()
            if not raw or raw in {"[]", "none", "None"}:
                return []
            if raw.startswith("[") and raw.endswith("]"):
                inner = raw[1:-1].strip()
                if not inner:
                    return []
                return [p.strip().strip("'\"") for p in inner.split(",") if p.strip()]
            return [p.strip() for p in raw.split(",") if p.strip()]
    return []
