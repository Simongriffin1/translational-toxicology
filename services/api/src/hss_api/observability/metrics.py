"""Metrics abstraction (Phase 15)."""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from typing import Protocol


class MetricsPort(Protocol):
    def incr(self, name: str, *, value: float = 1.0, tags: dict[str, str] | None = None) -> None:
        ...

    def timing(
        self, name: str, duration_ms: float, *, tags: dict[str, str] | None = None
    ) -> None:
        ...


@dataclass
class NoOpMetrics:
    def incr(self, name: str, *, value: float = 1.0, tags: dict[str, str] | None = None) -> None:
        return None

    def timing(
        self, name: str, duration_ms: float, *, tags: dict[str, str] | None = None
    ) -> None:
        return None


@dataclass
class InMemoryMetrics:
    """Test/dev sink that records counters and timings."""

    counters: dict[str, float] = field(default_factory=dict)
    timings: list[tuple[str, float]] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock)

    def incr(self, name: str, *, value: float = 1.0, tags: dict[str, str] | None = None) -> None:
        key = name if not tags else f"{name}|{sorted(tags.items())}"
        with self._lock:
            self.counters[key] = self.counters.get(key, 0.0) + value

    def timing(
        self, name: str, duration_ms: float, *, tags: dict[str, str] | None = None
    ) -> None:
        with self._lock:
            self.timings.append((name, duration_ms))


_metrics: MetricsPort = NoOpMetrics()


def configure_metrics(backend: str) -> MetricsPort:
    global _metrics
    if backend == "prometheus":
        # Prometheus client wiring is deployment-specific; keep noop until scrape endpoint exists.
        _metrics = NoOpMetrics()
    elif backend == "memory":
        _metrics = InMemoryMetrics()
    else:
        _metrics = NoOpMetrics()
    return _metrics


def get_metrics() -> MetricsPort:
    return _metrics
