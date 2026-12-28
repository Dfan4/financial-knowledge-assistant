"""Typed exception hierarchy for the EU AI Act pre-triage client."""

from __future__ import annotations


class TriageError(Exception):
    """Base exception for controlled errors in the pre-triage pipeline."""


class ConfigurationError(TriageError):
    """Raised when required runtime configuration or credentials are missing or invalid."""


class TransientLLMError(TriageError):
    """Raised when transient provider/network failures persist after bounded retries."""

    def __init__(
        self,
        message: str,
        *,
        attempts: int | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.status_code = status_code


class InvalidAssessmentError(TriageError):
    """Raised when the LLM returns an empty, blocked, or schema-invalid assessment."""

    def __init__(
        self,
        message: str,
        *,
        validation_issues: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.validation_issues = validation_issues
