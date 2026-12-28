"""Offline unit tests for GeminiSettings environment configuration."""

from __future__ import annotations

from pathlib import Path

import pytest

from financial_knowledge_assistant.config import DEFAULT_GEMINI_MODEL, GeminiSettings
from financial_knowledge_assistant.exceptions import ConfigurationError


class TestGeminiSettings:
    """Tests for GeminiSettings loading, defaults, and .env isolation."""

    def test_default_model_matches_env_example(self) -> None:
        env_example = Path(__file__).resolve().parents[1] / ".env.example"
        lines = env_example.read_text(encoding="utf-8").splitlines()
        model_lines = [line for line in lines if line.startswith("GEMINI_MODEL=")]
        assert model_lines == [f"GEMINI_MODEL={DEFAULT_GEMINI_MODEL}"]

    def test_from_env_loads_explicit_environment_variables(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-12345")
        monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash")

        settings = GeminiSettings.from_env()

        assert settings.api_key.get_secret_value() == "test-fake-key-12345"
        assert settings.model == "gemini-3.5-flash"
        assert settings.temperature == 0.0
        assert settings.max_attempts == 3

    def test_from_env_uses_default_model_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-12345")
        monkeypatch.delenv("GEMINI_MODEL", raising=False)

        settings = GeminiSettings.from_env()
        assert settings.model == DEFAULT_GEMINI_MODEL

    @pytest.mark.parametrize("bad_key", ["", "   ", "your_gemini_api_key_here", "CHANGEME"])
    def test_from_env_rejects_missing_or_placeholder_api_key(
        self, monkeypatch: pytest.MonkeyPatch, bad_key: str
    ) -> None:
        monkeypatch.setenv("GEMINI_API_KEY", bad_key)

        with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
            GeminiSettings.from_env()

    def test_from_env_does_not_read_dotenv_by_default(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        dotenv_file = tmp_path / ".env"
        dotenv_file.write_text("GEMINI_API_KEY=fake-from-dotenv-file\n", encoding="utf-8")

        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)

        with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
            GeminiSettings.from_env()

    def test_from_env_reads_dotenv_only_when_explicitly_opted_in(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        dotenv_file = tmp_path / ".env"
        dotenv_file.write_text(
            "GEMINI_API_KEY=fake-from-temp-dotenv\nGEMINI_MODEL=gemini-3.5-flash-lite\n",
            encoding="utf-8",
        )

        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("GEMINI_MODEL", raising=False)

        settings = GeminiSettings.from_env(load_dotenv_file=True, dotenv_path=dotenv_file)

        assert settings.api_key.get_secret_value() == "fake-from-temp-dotenv"
        assert settings.model == "gemini-3.5-flash-lite"
