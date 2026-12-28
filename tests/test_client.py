"""Offline unit tests for GeminiTriageClient with mocked google-genai responses."""

from __future__ import annotations

import json
import logging
from datetime import UTC
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from google.genai import _transformers
from google.genai import errors as genai_errors
from pydantic import SecretStr

from financial_knowledge_assistant.client import (
    GeminiTriageClient,
    _build_gemini_response_schema,
    sanitize_text,
)
from financial_knowledge_assistant.config import GeminiSettings
from financial_knowledge_assistant.exceptions import (
    InvalidAssessmentError,
    TransientLLMError,
    TriageError,
)
from financial_knowledge_assistant.prompts import DISCLAIMERS, PROMPT_VERSION
from financial_knowledge_assistant.schemas import AIUseCaseInput, ComplianceAssessment


def _sample_use_case(*, output_language: str = "es") -> AIUseCaseInput:
    return AIUseCaseInput(
        name="Synthetic Retail Credit Scoring",
        description=(
            "Evaluates synthetic applicant financial profiles to propose a preliminary "
            "creditworthiness score reviewed by an underwriting officer."
        ),
        banking_domain="Retail Credit",
        uses_personal_data=True,
        interprets_legal_or_internal_docs=False,
        decision_autonomy="human_in_the_loop",
        personal_data_categories=["Synthetic income", "Synthetic repayment history"],
        target_users="Retail underwriting officers",
        output_language=output_language,  # type: ignore[arg-type]
    )


def _valid_assessment_json(*, lang: str = "es") -> str:
    if lang == "en":
        payload = {
            "risk_level": "high_risk",
            "eu_ai_act_role": "deployer",
            "confidence_level": "medium",
            "requires_human_review": True,
            "rationale": (
                "Retail creditworthiness scoring directly influences natural persons' access "
                "to essential financial services and therefore warrants high-risk pre-triage."
            ),
            "identified_risks": [
                "Potential discriminatory bias in creditworthiness scoring",
                "Limited transparency in adverse lending recommendations",
            ],
            "applicable_obligations": [
                "Maintain risk management and data governance controls",
                "Ensure effective human oversight prior to final credit decisions",
            ],
            "information_gaps": [
                "Clarify whether the bank fine-tunes a vendor model or builds it in-house"
            ],
        }
    else:
        payload = {
            "risk_level": "high_risk",
            "eu_ai_act_role": "deployer",
            "confidence_level": "medium",
            "requires_human_review": True,
            "rationale": (
                "La evaluación de solvencia crediticia minorista afecta al acceso de personas "
                "físicas a servicios financieros esenciales y requiere revisión humana formal."
            ),
            "identified_risks": [
                "Posible sesgo discriminatorio en la puntuación crediticia",
                "Falta de explicabilidad ante denegaciones preliminares de crédito",
            ],
            "applicable_obligations": [
                "Implantar controles de gestión de riesgos y gobernanza de datos",
                "Garantizar supervisión humana efectiva antes de la decisión final",
            ],
            "information_gaps": [
                "Confirmar si el modelo es de un proveedor externo o entrenado internamente"
            ],
        }
    return json.dumps(payload, ensure_ascii=False)


class _FakeModels:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _FakeGenAIClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self.models = _FakeModels(outcomes)


def _make_settings(*, api_key: str = "AIzaSyFakeSecretKeyValue1234567890") -> GeminiSettings:
    return GeminiSettings(
        api_key=SecretStr(api_key),
        model="gemini-3.5-flash-lite",
        temperature=0.0,
        max_attempts=3,
        initial_backoff_seconds=1.0,
        max_backoff_seconds=8.0,
    )


class TestSanitizeText:
    """Tests for defensive credential redaction in logs and error messages."""

    def test_redacts_exact_secret_and_common_key_patterns(self) -> None:
        raw = (
            "Request failed for https://generativelanguage.googleapis.com/v1beta/models"
            "?key=secret_query_val with token AIzaSyFakePatternKey987654321 and "
            "x-goog-api-key: another-secret and custom-secret-token"
        )

        cleaned = sanitize_text(raw, secrets=("custom-secret-token",))

        assert "secret_query_val" not in cleaned
        assert "AIzaSyFakePatternKey987654321" not in cleaned
        assert "another-secret" not in cleaned
        assert "custom-secret-token" not in cleaned
        assert "[REDACTED]" in cleaned


class TestGeminiTriageClient:
    """Offline tests covering structured outputs, retries, validation, and log hygiene."""

    @pytest.mark.parametrize("lang", ["es", "en"])
    def test_happy_path_returns_deterministic_triage_result(self, lang: str) -> None:
        fake_response = SimpleNamespace(
            text=_valid_assessment_json(lang=lang),
            candidates=[SimpleNamespace(finish_reason="STOP")],
            prompt_feedback=None,
            usage_metadata=SimpleNamespace(
                prompt_token_count=250,
                candidates_token_count=120,
                total_token_count=370,
            ),
        )
        fake_genai = _FakeGenAIClient([fake_response])
        client = GeminiTriageClient(
            _make_settings(),
            genai_client=fake_genai,
            sleep_fn=lambda _: None,
        )

        result = client.assess(_sample_use_case(output_language=lang))

        assert result.assessment.risk_level == "high_risk"
        assert result.assessment.eu_ai_act_role == "deployer"
        assert result.assessment.requires_human_review is True
        assert result.disclaimer == DISCLAIMERS[lang]  # type: ignore[index]
        assert result.model == "gemini-3.5-flash-lite"
        assert result.prompt_version == PROMPT_VERSION
        assert result.assessed_at.tzinfo == UTC
        assert result.latency_ms >= 0
        assert result.input_tokens == 250
        assert result.output_tokens == 120
        assert result.total_tokens == 370

        assert len(fake_genai.models.calls) == 1
        call = fake_genai.models.calls[0]
        assert call["model"] == "gemini-3.5-flash-lite"
        assert call["config"].response_mime_type == "application/json"
        assert call["config"].response_schema == _build_gemini_response_schema(ComplianceAssessment)
        assert call["config"].temperature == 0.0

    def test_generation_config_schema_omits_additional_properties_for_gemini_api(self) -> None:
        client = GeminiTriageClient(_make_settings(), sleep_fn=lambda _: None)
        config = client._build_generation_config(_sample_use_case(output_language="es"))

        assert isinstance(config.response_schema, dict)
        assert "additionalProperties" not in json.dumps(config.response_schema)
        assert set(config.response_schema["properties"].keys()) == set(
            ComplianceAssessment.model_fields.keys()
        )

        # Verify ComplianceAssessment itself still enforces extra="forbid" locally.
        assert ComplianceAssessment.model_json_schema()["additionalProperties"] is False

        # Verify google-genai's transformer omits additional_properties in the wire payload.
        transformed = _transformers.t_schema(None, config.response_schema)
        assert transformed is not None
        serialized_payload = json.dumps(transformed.model_dump(exclude_none=True, mode="json"))
        assert "additional_properties" not in serialized_payload
        assert "additionalProperties" not in serialized_payload

    def test_handles_missing_usage_metadata_gracefully(self) -> None:
        fake_response = SimpleNamespace(
            text=_valid_assessment_json(lang="es"),
            candidates=[SimpleNamespace(finish_reason="STOP")],
            prompt_feedback=None,
            usage_metadata=None,
        )
        fake_genai = _FakeGenAIClient([fake_response])
        client = GeminiTriageClient(
            _make_settings(),
            genai_client=fake_genai,
            sleep_fn=lambda _: None,
        )

        result = client.assess(_sample_use_case(output_language="es"))

        assert result.input_tokens is None
        assert result.output_tokens is None
        assert result.total_tokens is None

    @pytest.mark.parametrize(
        "transient_exc",
        [
            genai_errors.ClientError(429, {"error": {"message": "Rate limit exceeded"}}),
            genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}}),
            httpx.ReadTimeout("Timed out waiting for response"),
        ],
    )
    def test_retries_transient_errors_and_succeeds_on_later_attempt(
        self, transient_exc: Exception
    ) -> None:
        fake_response = SimpleNamespace(
            text=_valid_assessment_json(lang="es"),
            candidates=[SimpleNamespace(finish_reason="STOP")],
            prompt_feedback=None,
            usage_metadata=None,
        )
        fake_genai = _FakeGenAIClient([transient_exc, fake_response])
        sleeps: list[float] = []
        client = GeminiTriageClient(
            _make_settings(),
            genai_client=fake_genai,
            sleep_fn=sleeps.append,
        )

        result = client.assess(_sample_use_case(output_language="es"))

        assert result.assessment.risk_level == "high_risk"
        assert len(fake_genai.models.calls) == 2
        assert sleeps == [1.0]

    def test_raises_transient_error_after_exhausting_max_attempts(self) -> None:
        secret = "AIzaSySuperSecretForRetryTest999999"
        err = genai_errors.ClientError(
            429,
            {"error": {"message": f"Quota exceeded for key={secret}"}},
        )
        fake_genai = _FakeGenAIClient([err, err, err])
        sleeps: list[float] = []
        client = GeminiTriageClient(
            _make_settings(api_key=secret),
            genai_client=fake_genai,
            sleep_fn=sleeps.append,
        )

        with pytest.raises(TransientLLMError) as exc_info:
            client.assess(_sample_use_case())

        assert exc_info.value.attempts == 3
        assert exc_info.value.status_code == 429
        assert sleeps == [1.0, 2.0]
        assert secret not in str(exc_info.value)
        assert "[REDACTED]" in str(exc_info.value)

    @pytest.mark.parametrize("status_code", [400, 401, 403])
    def test_does_not_retry_non_transient_api_errors_and_redacts_secret(
        self, status_code: int, caplog: pytest.LogCaptureFixture
    ) -> None:
        secret = "AIzaSyNonTransientSecret1234567890"
        err = genai_errors.ClientError(
            status_code,
            {"error": {"message": f"Auth failed with https://api.example?key={secret}"}},
        )
        fake_genai = _FakeGenAIClient([err])
        sleeps: list[float] = []
        client = GeminiTriageClient(
            _make_settings(api_key=secret),
            genai_client=fake_genai,
            sleep_fn=sleeps.append,
        )

        with caplog.at_level(logging.ERROR), pytest.raises(TriageError) as exc_info:
            client.assess(_sample_use_case())

        assert not isinstance(exc_info.value, TransientLLMError)
        assert len(fake_genai.models.calls) == 1
        assert sleeps == []
        assert secret not in str(exc_info.value)
        assert secret not in caplog.text

    def test_fails_immediately_on_empty_or_blocked_response(self) -> None:
        empty_response = SimpleNamespace(
            text="   ",
            candidates=[SimpleNamespace(finish_reason="STOP")],
            prompt_feedback=None,
            usage_metadata=None,
        )
        blocked_response = SimpleNamespace(
            text=None,
            candidates=[SimpleNamespace(finish_reason="SAFETY")],
            prompt_feedback=None,
            usage_metadata=None,
        )

        for response in (empty_response, blocked_response):
            fake_genai = _FakeGenAIClient([response])
            sleeps: list[float] = []
            client = GeminiTriageClient(
                _make_settings(),
                genai_client=fake_genai,
                sleep_fn=sleeps.append,
            )

            with pytest.raises(InvalidAssessmentError):
                client.assess(_sample_use_case())

            assert len(fake_genai.models.calls) == 1
            assert sleeps == []

    def test_validation_error_fails_without_self_correction_or_data_leakage(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        secret = "AIzaSyValidationSecretKey123456789"
        use_case = _sample_use_case(output_language="es")
        invalid_payload = json.dumps(
            {
                "risk_level": "high_risk",
                "eu_ai_act_role": "deployer",
                "confidence_level": "high",
                "requires_human_review": False,
                "rationale": "UNIQUE_RAW_LLM_JSON_MARKER_SHOULD_NOT_BE_LOGGED_12345",
                "identified_risks": ["Sesgo potencial"],
                "applicable_obligations": ["Supervisión humana"],
                "information_gaps": [],
            }
        )
        fake_response = SimpleNamespace(
            text=invalid_payload,
            candidates=[SimpleNamespace(finish_reason="STOP")],
            prompt_feedback=None,
            usage_metadata=None,
        )
        fake_genai = _FakeGenAIClient([fake_response])
        client = GeminiTriageClient(
            _make_settings(api_key=secret),
            genai_client=fake_genai,
            sleep_fn=lambda _: None,
        )

        with caplog.at_level(logging.WARNING), pytest.raises(InvalidAssessmentError) as exc_info:
            client.assess(use_case)

        assert len(fake_genai.models.calls) == 1
        assert len(exc_info.value.validation_issues) >= 1
        assert any("requires_human_review" in issue for issue in exc_info.value.validation_issues)

        combined_output = f"{exc_info.value}\n{caplog.text}"
        assert use_case.description not in combined_output
        assert "UNIQUE_RAW_LLM_JSON_MARKER_SHOULD_NOT_BE_LOGGED_12345" not in combined_output
        assert secret not in combined_output
