"""Error-tracking abstraction (Phase 15)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class ErrorTrackerPort(Protocol):
    def capture_exception(self, exc: BaseException, *, context: dict[str, Any] | None = None) -> None:
        ...

    def capture_message(self, message: str, *, level: str = "error") -> None:
        ...


@dataclass
class NoOpErrorTracker:
    def capture_exception(
        self, exc: BaseException, *, context: dict[str, Any] | None = None
    ) -> None:
        return None

    def capture_message(self, message: str, *, level: str = "error") -> None:
        return None


@dataclass
class RecordingErrorTracker:
    """In-memory tracker for tests."""

    exceptions: list[BaseException] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)

    def capture_exception(
        self, exc: BaseException, *, context: dict[str, Any] | None = None
    ) -> None:
        self.exceptions.append(exc)

    def capture_message(self, message: str, *, level: str = "error") -> None:
        self.messages.append(message)


_tracker: ErrorTrackerPort = NoOpErrorTracker()


def configure_error_tracking(backend: str, *, dsn: str | None = None) -> ErrorTrackerPort:
    global _tracker
    if backend == "sentry":
        if not dsn:
            raise ValueError("SENTRY_DSN required for sentry error tracking")
        # Avoid hard dependency; noop until sentry-sdk is an approved production dep.
        _tracker = NoOpErrorTracker()
    elif backend == "recording":
        _tracker = RecordingErrorTracker()
    else:
        _tracker = NoOpErrorTracker()
    return _tracker


def get_error_tracker() -> ErrorTrackerPort:
    return _tracker
