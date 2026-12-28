"""Offline unit tests for the manual pre-triage CLI entrypoint."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from financial_knowledge_assistant import cli
from financial_knowledge_assistant.config import GeminiSettings
from financial_knowledge_assistant.exceptions import ConfigurationError
from financial_knowledge_assistant.prompts import DISCLAIMERS, PROMPT_VERSION
from financial_knowledge_assistant.schemas import AIUseCaseInput, ComplianceAssessment, TriageResult


class _StubClient:
    def __init__(self, captured_inputs: list[AIUseCaseInput]) -> None:
        self._captured_inputs = captured_inputs

    def assess(self, use_case: AIUseCaseInput) -> TriageResult:
        self._captured_inputs.append(use_case)
        return TriageResult(
            assessment=ComplianceAssessment(
                risk_level="high_risk",
                eu_ai_act_role="deployer",
                confidence_level="medium",
                requires_human_review=True,
                rationale=(
                    "Evaluación preliminar en español con acentos (crédito, revisión, "
                    "clasificación) para verificar codificación UTF-8."
                ),
                identified_risks=["Posible sesgo algorítmico en evaluación crediticia"],
                applicable_obligations=["Supervisión humana y documentación técnica"],
                information_gaps=["Confirmar procedencia del modelo base"],
            ),
            disclaimer=DISCLAIMERS[use_case.output_language],
            model="gemini-3.5-flash-lite",
            prompt_version=PROMPT_VERSION,
            assessed_at=datetime(2026, 12, 28, 17, 0, 0, tzinfo=UTC),
            latency_ms=123,
            input_tokens=200,
            output_tokens=100,
            total_tokens=300,
        )


def _dummy_settings() -> GeminiSettings:
    return GeminiSettings(api_key=SecretStr("test-cli-fake-key"))


class TestCLI:
    """Tests for python -m financial_knowledge_assistant.cli."""

    def test_default_synthetic_case_outputs_utf8_json(self) -> None:
        captured: list[AIUseCaseInput] = []
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = cli.main(
            ["--lang", "es"],
            settings_loader=_dummy_settings,
            client_factory=lambda _: _StubClient(captured),  # type: ignore[arg-type,return-value]
            stdout=stdout,
            stderr=stderr,
        )

        assert exit_code == 0
        assert stderr.getvalue() == ""
        assert len(captured) == 1
        assert captured[0].output_language == "es"

        parsed = json.loads(stdout.getvalue())
        assert parsed["assessment"]["risk_level"] == "high_risk"
        assert "evaluación" in parsed["assessment"]["rationale"].casefold()
        assert parsed["disclaimer"] == DISCLAIMERS["es"]
        assert parsed["prompt_version"] == PROMPT_VERSION

    def test_loads_custom_input_file_and_overrides_language(self, tmp_path: Path) -> None:
        input_file = tmp_path / "case.json"
        input_file.write_text(
            json.dumps(
                {
                    "name": "Internal Regulatory Digest",
                    "description": (
                        "Summarizes public European supervisory guidelines for internal "
                        "risk teams without using customer personal data."
                    ),
                    "banking_domain": "Internal Compliance",
                    "uses_personal_data": False,
                    "interprets_legal_or_internal_docs": True,
                    "decision_autonomy": "advisory_only",
                    "output_language": "es",
                }
            ),
            encoding="utf-8",
        )

        captured: list[AIUseCaseInput] = []
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = cli.main(
            ["--input", str(input_file), "--lang", "en"],
            settings_loader=_dummy_settings,
            client_factory=lambda _: _StubClient(captured),  # type: ignore[arg-type,return-value]
            stdout=stdout,
            stderr=stderr,
        )

        assert exit_code == 0
        assert len(captured) == 1
        assert captured[0].name == "Internal Regulatory Digest"
        assert captured[0].output_language == "en"

        parsed = json.loads(stdout.getvalue())
        assert parsed["disclaimer"] == DISCLAIMERS["en"]

    def test_returns_non_zero_exit_code_on_configuration_error(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        def _failing_loader() -> GeminiSettings:
            raise ConfigurationError("GEMINI_API_KEY is missing.")

        exit_code = cli.main(
            [],
            settings_loader=_failing_loader,
            stdout=stdout,
            stderr=stderr,
        )

        assert exit_code == 1
        assert stdout.getvalue() == ""
        assert "GEMINI_API_KEY is missing." in stderr.getvalue()

    def test_write_utf8_line_falls_back_when_stream_rejects_unicode(self) -> None:
        class _AsciiOnlyStream(io.StringIO):
            def __init__(self) -> None:
                super().__init__()
                self.raw_bytes = io.BytesIO()
                self.buffer: Any = self.raw_bytes

            def write(self, s: str) -> int:
                s.encode("ascii")
                return super().write(s)

        stream = _AsciiOnlyStream()
        cli._write_utf8_line(stream, "Evaluación de crédito")

        assert stream.raw_bytes.getvalue().decode("utf-8") == "Evaluación de crédito\n"
