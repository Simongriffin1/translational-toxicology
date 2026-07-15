"""Immutable provenance records for scientific results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class ProvenanceRecord:
    method_name: str
    method_version: str
    config_version: str
    input_hashes: tuple[str, ...]
    processing_steps: tuple[str, ...]
    timestamp_utc: str
    random_seed: int | None = None
    uncertainty_status: str = "not_applicable"
    extra: tuple[tuple[str, str], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class ImmutableResultBundle:
    result_id: str
    result_version: str
    payload: dict[str, Any]
    provenance: ProvenanceRecord
    limitations: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "result_id": self.result_id,
            "result_version": self.result_version,
            "payload": self.payload,
            "provenance": self.provenance.to_dict(),
            "limitations": list(self.limitations),
        }
