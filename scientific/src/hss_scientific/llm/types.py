"""Shared types for the LLM adapter and copilot agents."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field


class LLMMode(StrEnum):
    DISABLED = "disabled"
    MOCK = "mock"
    LIVE = "live"


class MessageRole(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: MessageRole
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role.value, "content": self.content}


@dataclass(frozen=True, slots=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ModelMetadata:
    provider_name: str
    model_name: str
    provider_version: str
    mode_label: Literal["disabled", "mock", "live"]

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class StructuredGenerationResult(Generic[T]):
    """Typed LLM result with full governance metadata."""

    data: T
    request_id: str
    prompt_version: str
    model: ModelMetadata
    token_usage: TokenUsage
    latency_ms: int
    timestamp_utc: str
    seed: int | None = None
    warning: str | None = None
    raw_response_redacted: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "data": self.data.model_dump(mode="json"),
            "request_id": self.request_id,
            "prompt_version": self.prompt_version,
            "model": self.model.to_dict(),
            "token_usage": self.token_usage.to_dict(),
            "latency_ms": self.latency_ms,
            "timestamp_utc": self.timestamp_utc,
            "seed": self.seed,
            "warning": self.warning,
            "raw_response_redacted": dict(self.raw_response_redacted),
        }


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


class ConfidenceCategory(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT = "insufficient"


class AgreementStatus(StrEnum):
    AGREEMENT = "agreement"
    PARTIAL = "partial"
    CONTRADICTION = "contradiction"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class CriticVerdict(StrEnum):
    APPROVE = "approve"
    FLAG = "flag"
    REJECT = "reject"


class ClaimNatureLabel(StrEnum):
    OBSERVED = "observed"
    GENERATED = "generated"
    INFERRED = "inferred"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class OntologyMappingProposal(BaseModel):
    model_config = {"extra": "forbid"}

    field_name: str
    raw_text: str
    proposed_ontology_id: str | None = None
    proposed_label: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    finalized: bool = False
    note: str | None = None


class UnresolvedField(BaseModel):
    model_config = {"extra": "forbid"}

    field_name: str
    reason: str
    suggested_follow_up: str | None = None


class AmbiguityNote(BaseModel):
    model_config = {"extra": "forbid"}

    topic: str
    description: str
    options: list[str] = Field(default_factory=list)


class EvidenceRef(BaseModel):
    model_config = {"extra": "forbid"}

    evidence_id: str
    claim_nature: ClaimNatureLabel = ClaimNatureLabel.UNKNOWN


class ContributedArtifact(BaseModel):
    model_config = {"extra": "forbid"}

    artifact_id: str
    artifact_kind: str
    role: str
