"""Typed errors for transcriptomic generation providers."""

from __future__ import annotations


class ProviderError(Exception):
    """Base provider failure (never silently swapped for mock data)."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable


class RetryableProviderError(ProviderError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=True)


class PermanentProviderError(ProviderError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=False)


class ValidationProviderError(PermanentProviderError):
    """Request or response failed schema / capability validation."""


class UnsupportedRequestError(PermanentProviderError):
    """Model or request shape is not supported by the active provider."""


class CredentialsMissingError(PermanentProviderError):
    """Live mode requested without credentials (fail-closed)."""


class SilentFallbackForbiddenError(PermanentProviderError):
    """Raised if code paths attempt to substitute mock data in live mode."""
