"""Gemini Structured Outputs client for EU AI Act preliminary compliance pre-triage."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError

from financial_knowledge_assistant.config import GeminiSettings
from financial_knowledge_assistant.exceptions import (
    InvalidAssessmentError,
    TransientLLMError,
    TriageError,
)
from financial_knowledge_assistant.prompts import (
    PROMPT_VERSION,
    build_system_instruction,
    build_user_prompt,
    get_disclaimer,
)
from financial_knowledge_assistant.schemas import (
    AIUseCaseInput,
    ComplianceAssessment,
    TriageResult,
)

logger = logging.getLogger(__name__)

_TRANSIENT_HTTP_STATUS_CODES = frozenset({429, 503})
_BLOCKED_FINISH_REASONS = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "MALFORMED_FUNCTION_CALL",
        "OTHER",
    }
)

_GOOGLE_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{10,}")
_QUERY_KEY_PATTERN = re.compile(r"(?i)([?&](?:api_?)?key=)([^&\s'\"\\]+)")
_HEADER_OR_ASSIGN_KEY_PATTERN = re.compile(
    r"(?i)((?:x-goog-api-key|authorization|api[_-]?key)\s*[:=]\s*['\"]?)([^\s'\",;\\]+)"
)


def _strip_additional_properties(node: Any) -> Any:
    """Recursively remove JSON Schema 'additionalProperties' keys unsupported by Gemini API."""
    if isinstance(node, dict):
        return {
            key: _strip_additional_properties(value)
            for key, value in node.items()
            if key != "additionalProperties"
        }
    if isinstance(node, list):
        return [_strip_additional_properties(item) for item in node]
    return node


def _build_gemini_response_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    """Build a Gemini-compatible JSON schema from a Pydantic model without additionalProperties."""
    return _strip_additional_properties(model_cls.model_json_schema())


def sanitize_text(text: str, *, secrets: Iterable[str] = ()) -> str:
    """Redact exact secret values and common credential patterns from logs and errors."""
    sanitized = text
    for secret in secrets:
        if secret:
            sanitized = sanitized.replace(secret, "[REDACTED]")
    sanitized = _GOOGLE_API_KEY_PATTERN.sub("[REDACTED]", sanitized)
    sanitized = _QUERY_KEY_PATTERN.sub(r"\1[REDACTED]", sanitized)
    sanitized = _HEADER_OR_ASSIGN_KEY_PATTERN.sub(r"\1[REDACTED]", sanitized)
    return sanitized


def _is_transient_error(exc: Exception) -> tuple[bool, int | None]:
    """Return (is_transient, status_code) for retry decisions."""
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        status_code = code if isinstance(code, int) else None
        return status_code in _TRANSIENT_HTTP_STATUS_CODES, status_code

    if isinstance(
        exc,
        (
            TimeoutError,
            ConnectionError,
            OSError,
            httpx.TimeoutException,
            httpx.NetworkError,
        ),
    ):
        return True, None

    return False, None


def _extract_block_reason(response: Any) -> str | None:
    """Return a human-readable block reason if the model response was blocked."""
    prompt_feedback = getattr(response, "prompt_feedback", None)
    if prompt_feedback is not None:
        block_reason = getattr(prompt_feedback, "block_reason", None)
        if block_reason:
            reason_name = getattr(block_reason, "name", str(block_reason))
            if reason_name and reason_name != "BLOCKED_REASON_UNSPECIFIED":
                return f"prompt_blocked:{reason_name}"

    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        finish_reason = getattr(candidate, "finish_reason", None)
        if finish_reason is not None:
            reason_name = getattr(finish_reason, "name", str(finish_reason))
            normalized = reason_name.split(".")[-1].upper()
            if normalized in _BLOCKED_FINISH_REASONS:
                return f"finish_reason:{normalized}"

    return None


def _extract_response_text(response: Any) -> str:
    """Extract non-empty text from a Gemini response or fail immediately if blocked/empty."""
    block_reason = _extract_block_reason(response)
    if block_reason is not None:
        raise InvalidAssessmentError(
            f"Gemini response was blocked before producing an assessment ({block_reason})."
        )

    try:
        raw_text = getattr(response, "text", None)
    except ValueError:
        raise InvalidAssessmentError(
            "Gemini response did not contain accessible text content."
        ) from None

    if not isinstance(raw_text, str) or not raw_text.strip():
        raise InvalidAssessmentError("Gemini returned an empty response payload.")

    return raw_text


def _extract_token_usage(response: Any) -> tuple[int | None, int | None, int | None]:
    """Defensively extract token counts from response.usage_metadata."""
    metadata = getattr(response, "usage_metadata", None)
    if metadata is None:
        return None, None, None

    def _safe_non_negative_int(attr_name: str) -> int | None:
        value = getattr(metadata, attr_name, None)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        return None

    return (
        _safe_non_negative_int("prompt_token_count"),
        _safe_non_negative_int("candidates_token_count"),
        _safe_non_negative_int("total_token_count"),
    )


def _format_validation_issues(
    exc: ValidationError,
    *,
    secrets: Iterable[str],
) -> tuple[str, ...]:
    """Build sanitized (field, reason) summaries without raw input or raw JSON."""
    issues: list[str] = []
    for error in exc.errors(include_url=False, include_input=False):
        loc = ".".join(str(part) for part in error.get("loc", ())) or "model"
        msg = sanitize_text(str(error.get("msg", "validation error")), secrets=secrets)
        issues.append(f"{loc}: {msg}")
    return tuple(issues)


class GeminiTriageClient:
    """Client that executes EU AI Act pre-triage using Gemini Structured Outputs."""

    def __init__(
        self,
        settings: GeminiSettings,
        *,
        genai_client: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._genai_client = genai_client
        self._sleep_fn = sleep_fn

    def _get_genai_client(self) -> Any:
        if self._genai_client is None:
            self._genai_client = genai.Client(api_key=self._settings.api_key.get_secret_value())
        return self._genai_client

    def _secret_values(self) -> tuple[str, ...]:
        return (self._settings.api_key.get_secret_value(),)

    def _build_generation_config(
        self, use_case: AIUseCaseInput
    ) -> genai_types.GenerateContentConfig:
        return genai_types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_build_gemini_response_schema(ComplianceAssessment),
            system_instruction=build_system_instruction(use_case.output_language),
            temperature=self._settings.temperature,
        )

    def assess(self, use_case: AIUseCaseInput) -> TriageResult:
        """Run EU AI Act pre-triage for a validated AIUseCaseInput and return TriageResult."""
        config = self._build_generation_config(use_case)
        user_prompt = build_user_prompt(use_case)
        client = self._get_genai_client()

        start_time = time.perf_counter()
        response = self._call_with_retries(
            client=client,
            user_prompt=user_prompt,
            config=config,
        )
        latency_ms = max(0, int(round((time.perf_counter() - start_time) * 1000)))

        raw_text = _extract_response_text(response)
        assessment = self._validate_assessment_json(raw_text)
        input_tokens, output_tokens, total_tokens = _extract_token_usage(response)

        return TriageResult(
            assessment=assessment,
            disclaimer=get_disclaimer(use_case.output_language),
            model=self._settings.model,
            prompt_version=PROMPT_VERSION,
            assessed_at=datetime.now(UTC),
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    def _call_with_retries(
        self,
        *,
        client: Any,
        user_prompt: str,
        config: genai_types.GenerateContentConfig,
    ) -> Any:
        secrets = self._secret_values()
        max_attempts = self._settings.max_attempts

        for attempt in range(1, max_attempts + 1):
            try:
                return client.models.generate_content(
                    model=self._settings.model,
                    contents=user_prompt,
                    config=config,
                )
            except Exception as exc:
                is_transient, status_code = _is_transient_error(exc)
                sanitized_detail = sanitize_text(str(exc), secrets=secrets)

                if not is_transient:
                    logger.error(
                        "Non-transient Gemini error (model=%s, status_code=%s): %s",
                        self._settings.model,
                        status_code,
                        sanitized_detail,
                    )
                    raise TriageError(
                        f"Gemini request failed (status={status_code}): {sanitized_detail}"
                    ) from None

                if attempt < max_attempts:
                    delay = min(
                        self._settings.initial_backoff_seconds * (2 ** (attempt - 1)),
                        self._settings.max_backoff_seconds,
                    )
                    logger.warning(
                        "Transient Gemini error on attempt %d/%d (status_code=%s). "
                        "Retrying in %.2fs.",
                        attempt,
                        max_attempts,
                        status_code,
                        delay,
                    )
                    self._sleep_fn(delay)
                    continue

                logger.error(
                    "Transient Gemini error persisted after %d attempts "
                    "(model=%s, status_code=%s).",
                    attempt,
                    self._settings.model,
                    status_code,
                )
                raise TransientLLMError(
                    f"Gemini transient failure after {attempt} attempts "
                    f"(status={status_code}): {sanitized_detail}",
                    attempts=attempt,
                    status_code=status_code,
                ) from None

        raise TransientLLMError("Gemini request exhausted all retry attempts.")

    def _validate_assessment_json(self, raw_text: str) -> ComplianceAssessment:
        try:
            return ComplianceAssessment.model_validate_json(raw_text)
        except ValidationError as exc:
            issues = _format_validation_issues(exc, secrets=self._secret_values())
            logger.warning(
                "Gemini output failed ComplianceAssessment validation (model=%s): %s",
                self._settings.model,
                "; ".join(issues),
            )
            raise InvalidAssessmentError(
                "Model output failed ComplianceAssessment validation: " + "; ".join(issues),
                validation_issues=issues,
            ) from None
