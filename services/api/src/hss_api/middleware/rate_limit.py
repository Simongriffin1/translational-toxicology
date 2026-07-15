"""Rate limiting abstraction (Phase 14).

In-memory token bucket suitable for single-process staging/dev.
Production deployments should inject a shared store implementation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Protocol


class RateLimitExceeded(Exception):
    def __init__(self, *, retry_after_seconds: float) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__("rate_limit_exceeded")


class RateLimiterPort(Protocol):
    def check(self, key: str) -> None:
        """Raise RateLimitExceeded when the key exceeds the budget."""


@dataclass
class InMemoryRateLimiter:
    """Simple fixed-window counter. Not distributed."""

    requests_per_minute: int = 120
    _windows: dict[str, tuple[int, int]] = field(default_factory=dict)
    _lock: Lock = field(default_factory=Lock)

    def check(self, key: str) -> None:
        now_minute = int(time.time() // 60)
        with self._lock:
            count, window = self._windows.get(key, (0, now_minute))
            if window != now_minute:
                count, window = 0, now_minute
            count += 1
            self._windows[key] = (count, window)
            if count > self.requests_per_minute:
                raise RateLimitExceeded(retry_after_seconds=60.0 - (time.time() % 60.0))


class NoOpRateLimiter:
    def check(self, key: str) -> None:
        return None


_limiter: RateLimiterPort | None = None


def get_rate_limiter(*, enabled: bool, requests_per_minute: int) -> RateLimiterPort:
    global _limiter
    if _limiter is not None:
        return _limiter
    if not enabled:
        _limiter = NoOpRateLimiter()
    else:
        _limiter = InMemoryRateLimiter(requests_per_minute=requests_per_minute)
    return _limiter


def reset_rate_limiter() -> None:
    global _limiter
    _limiter = None
