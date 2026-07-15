"""Typed errors for LLM providers and copilot agents."""

from __future__ import annotations


class LLMError(Exception):
    """Base LLM failure (never silently swapped for mock data)."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable


class RetryableLLMError(LLMError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=True)


class PermanentLLMError(LLMError):
    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=False)


class CredentialsMissingError(PermanentLLMError):
    """Live mode requested without credentials (fail-closed)."""


class TimeoutLLMError(RetryableLLMError):
    """Provider call exceeded the configured timeout."""


class CancelledLLMError(PermanentLLMError):
    """Generation cancelled via cancel event."""


class StructuredOutputError(PermanentLLMError):
    """Provider response failed schema validation."""


class MalformedProviderResponseError(PermanentLLMError):
    """Provider returned an unparseable or unexpected payload."""


class PrivacyGuardError(PermanentLLMError):
    """Prompt rejected because it appears to contain raw matrix-like data."""


class PromptInjectionSanitizedWarning(Warning):
    """Raised (as warning) when untrusted text was sanitized."""


class SilentFallbackForbiddenError(PermanentLLMError):
    """Raised if code paths attempt to substitute mock data in live mode."""


class LLMDisabledError(PermanentLLMError):
    """AI copilot integration is disabled."""


class AgentValidationError(PermanentLLMError):
    """Agent rejected LLM output after domain validation."""
