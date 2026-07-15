"""Graceful shutdown / readiness gate (Phase 15)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


@dataclass
class GracefulShutdown:
    """Tracks draining state so readiness can return 503 during shutdown."""

    timeout_seconds: int = 30
    _draining: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def begin_drain(self) -> None:
        with self._lock:
            self._draining = True

    @property
    def is_draining(self) -> bool:
        with self._lock:
            return self._draining

    def ready(self) -> bool:
        return not self.is_draining


_shutdown = GracefulShutdown()


def get_shutdown_gate() -> GracefulShutdown:
    return _shutdown


def reset_shutdown_gate() -> None:
    global _shutdown
    _shutdown = GracefulShutdown()
