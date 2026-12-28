"""Runtime configuration for the Gemini pre-triage client."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Self

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, model_validator

from financial_knowledge_assistant.exceptions import ConfigurationError

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_PLACEHOLDER_API_KEYS = frozenset({"your_gemini_api_key_here", "changeme", "replace_me"})


class GeminiSettings(BaseModel):
    """Validated runtime settings for Gemini Structured Outputs calls."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    api_key: SecretStr = Field(
        ...,
        description="Gemini API key (never logged or serialized in plain text).",
    )
    model: str = Field(
        default=DEFAULT_GEMINI_MODEL,
        min_length=1,
        max_length=120,
        description="Gemini model identifier (defaults to .env.example value).",
    )
    temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
        description="Sampling temperature (0.0 for deterministic pre-triage).",
    )
    max_attempts: int = Field(
        default=3,
        ge=1,
        le=5,
        description="Maximum total attempts for transient errors (429/503/network).",
    )
    initial_backoff_seconds: float = Field(
        default=1.0,
        gt=0.0,
        le=30.0,
        description="Initial delay before retrying a transient error.",
    )
    max_backoff_seconds: float = Field(
        default=8.0,
        gt=0.0,
        le=60.0,
        description="Upper bound on exponential backoff delay in seconds.",
    )

    @model_validator(mode="after")
    def validate_settings(self) -> Self:
        raw_key = self.api_key.get_secret_value().strip()
        if not raw_key or raw_key.casefold() in _PLACEHOLDER_API_KEYS:
            raise ValueError("GEMINI_API_KEY must be a non-empty, non-placeholder credential.")
        if not self.model.strip():
            raise ValueError("GEMINI_MODEL must not be empty.")
        if self.max_backoff_seconds < self.initial_backoff_seconds:
            raise ValueError("max_backoff_seconds must be >= initial_backoff_seconds.")
        return self

    @classmethod
    def from_env(
        cls,
        *,
        load_dotenv_file: bool = False,
        dotenv_path: str | Path | None = None,
    ) -> GeminiSettings:
        """Build settings from environment variables.

        `.env` is NEVER read unless `load_dotenv_file=True` is passed explicitly.
        """
        if load_dotenv_file:
            load_dotenv(dotenv_path=dotenv_path, override=False)

        raw_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not raw_api_key or raw_api_key.casefold() in _PLACEHOLDER_API_KEYS:
            raise ConfigurationError(
                "GEMINI_API_KEY is missing or still uses a placeholder value. "
                "Set a valid key in your environment or local .env file."
            )

        raw_model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL

        try:
            return cls(
                api_key=SecretStr(raw_api_key),
                model=raw_model,
            )
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(part) for part in err["loc"]) or "settings"
                for err in exc.errors(include_url=False, include_input=False)
            )
            raise ConfigurationError(f"Invalid Gemini configuration for: {fields}.") from None
