"""Pydantic data contracts for EU AI Act preliminary compliance pre-triage."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

OutputLanguage = Literal["es", "en"]
DecisionAutonomy = Literal["advisory_only", "human_in_the_loop", "fully_automated"]
RiskLevel = Literal["prohibited", "high_risk", "limited_risk", "minimal_risk"]
EuAiActRole = Literal["provider", "deployer", "both", "unclear"]
ConfidenceLevel = Literal["high", "medium", "low"]

_MAX_DATA_CATEGORY_LENGTH = 100
_MAX_ASSESSMENT_ITEM_LENGTH = 300


def _validate_unique_non_empty_items(
    items: list[str],
    *,
    field_name: str,
    max_item_length: int,
) -> list[str]:
    """Validate that a list contains only non-empty, bounded, unique strings."""
    cleaned_items: list[str] = []
    seen: set[str] = set()

    for raw_item in items:
        item = raw_item.strip()
        if not item:
            raise ValueError(f"{field_name} must not contain empty or whitespace-only items.")
        if len(item) > max_item_length:
            raise ValueError(
                f"Each item in {field_name} must be at most {max_item_length} characters."
            )
        normalized = item.casefold()
        if normalized in seen:
            raise ValueError(f"{field_name} must not contain duplicate items: '{item}'.")
        seen.add(normalized)
        cleaned_items.append(item)

    return cleaned_items


class AIUseCaseInput(BaseModel):
    """Input contract describing a banking AI initiative for EU AI Act pre-triage."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(
        ...,
        min_length=3,
        max_length=150,
        description="Short descriptive name of the banking AI initiative.",
    )
    description: str = Field(
        ...,
        min_length=20,
        max_length=3000,
        description=(
            "Functional description of the AI use case, its business objective, "
            "and how it operates within the banking workflow."
        ),
    )
    banking_domain: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description=(
            "Banking or financial domain where the initiative operates "
            "(e.g., retail credit scoring, fraud detection, internal compliance)."
        ),
    )
    uses_personal_data: bool = Field(
        ...,
        description="Whether the AI system processes personal data of natural persons.",
    )
    interprets_legal_or_internal_docs: bool = Field(
        ...,
        description=(
            "Whether the AI system interprets regulations, contracts, or internal banking policies."
        ),
    )
    decision_autonomy: DecisionAutonomy = Field(
        ...,
        description=(
            "Operational autonomy level of the AI system: 'advisory_only', "
            "'human_in_the_loop', or 'fully_automated'."
        ),
    )
    personal_data_categories: list[str] = Field(
        default_factory=list,
        description=(
            "Optional list of personal data categories processed by the system "
            "(must be empty when uses_personal_data is False)."
        ),
    )
    target_users: str | None = Field(
        default=None,
        min_length=2,
        max_length=200,
        description="Optional description of internal or external end users of the system.",
    )
    output_language: OutputLanguage = Field(
        default="es",
        description=(
            "Target language ('es' or 'en') for free-text assessment fields and the "
            "deterministic non-binding disclaimer."
        ),
    )

    @field_validator("personal_data_categories")
    @classmethod
    def validate_personal_data_categories(cls, value: list[str]) -> list[str]:
        return _validate_unique_non_empty_items(
            value,
            field_name="personal_data_categories",
            max_item_length=_MAX_DATA_CATEGORY_LENGTH,
        )

    @model_validator(mode="after")
    def validate_personal_data_consistency(self) -> Self:
        if not self.uses_personal_data and self.personal_data_categories:
            raise ValueError(
                "personal_data_categories must be empty when uses_personal_data is False."
            )
        return self


class ComplianceAssessment(BaseModel):
    """Output contract for an EU AI Act preliminary compliance pre-triage assessment."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    risk_level: RiskLevel = Field(
        ...,
        description=(
            "Preliminary EU AI Act risk tier assigned to the initiative: "
            "'prohibited', 'high_risk', 'limited_risk', or 'minimal_risk'."
        ),
    )
    eu_ai_act_role: EuAiActRole = Field(
        ...,
        description=(
            "Preliminary EU AI Act operator role of the financial institution: "
            "'provider', 'deployer', 'both', or 'unclear'."
        ),
    )
    confidence_level: ConfidenceLevel = Field(
        ...,
        description=(
            "Self-assessed confidence in the preliminary triage classification: "
            "'high', 'medium', or 'low'."
        ),
    )
    requires_human_review: bool = Field(
        ...,
        description=(
            "Whether mandatory human compliance or legal review is required before proceeding. "
            "Must be True when risk_level is 'high_risk' or 'prohibited', or when "
            "confidence_level is 'low'."
        ),
    )
    rationale: str = Field(
        ...,
        min_length=20,
        max_length=2000,
        description=(
            "Clear, concise justification explaining the assigned risk_level, operator role, "
            "and review decision based on the initiative characteristics."
        ),
    )
    identified_risks: list[str] = Field(
        default_factory=list,
        description=(
            "Distinct regulatory, operational, or fundamental-rights risks identified "
            "for the initiative. Must contain at least one item for 'high_risk' or 'prohibited'."
        ),
    )
    applicable_obligations: list[str] = Field(
        default_factory=list,
        description=(
            "Distinct high-level EU AI Act obligations applicable to the initiative. "
            "Must be non-empty for 'high_risk' or 'prohibited', and whenever "
            "identified_risks contains any item."
        ),
    )
    information_gaps: list[str] = Field(
        default_factory=list,
        description=(
            "Missing facts or ambiguities needed to refine the preliminary triage. "
            "Must contain at least one item when confidence_level is 'low' or "
            "eu_ai_act_role is 'unclear'."
        ),
    )

    @field_validator("identified_risks")
    @classmethod
    def validate_identified_risks(cls, value: list[str]) -> list[str]:
        return _validate_unique_non_empty_items(
            value,
            field_name="identified_risks",
            max_item_length=_MAX_ASSESSMENT_ITEM_LENGTH,
        )

    @field_validator("applicable_obligations")
    @classmethod
    def validate_applicable_obligations(cls, value: list[str]) -> list[str]:
        return _validate_unique_non_empty_items(
            value,
            field_name="applicable_obligations",
            max_item_length=_MAX_ASSESSMENT_ITEM_LENGTH,
        )

    @field_validator("information_gaps")
    @classmethod
    def validate_information_gaps(cls, value: list[str]) -> list[str]:
        return _validate_unique_non_empty_items(
            value,
            field_name="information_gaps",
            max_item_length=_MAX_ASSESSMENT_ITEM_LENGTH,
        )

    @model_validator(mode="after")
    def validate_regulatory_consistency(self) -> Self:
        errors: list[str] = []

        if self.risk_level in ("high_risk", "prohibited"):
            if not self.requires_human_review:
                errors.append(
                    f"requires_human_review must be True when risk_level is '{self.risk_level}'."
                )
            if not self.identified_risks:
                errors.append(
                    "identified_risks must contain at least one item when "
                    f"risk_level is '{self.risk_level}'."
                )
            if not self.applicable_obligations:
                errors.append(
                    "applicable_obligations must contain at least one item when "
                    f"risk_level is '{self.risk_level}'."
                )
        elif self.identified_risks and not self.applicable_obligations:
            errors.append(
                "applicable_obligations must not be empty when identified_risks "
                "contains one or more items."
            )

        if self.confidence_level == "low":
            if not self.requires_human_review:
                errors.append("requires_human_review must be True when confidence_level is 'low'.")
            if not self.information_gaps:
                errors.append(
                    "information_gaps must contain at least one item when "
                    "confidence_level is 'low'."
                )

        if self.eu_ai_act_role == "unclear" and not self.information_gaps:
            errors.append(
                "information_gaps must contain at least one item when eu_ai_act_role is 'unclear'."
            )

        if errors:
            raise ValueError(" ".join(errors))

        return self


class TriageResult(BaseModel):
    """Deterministic Python-populated wrapper around a validated ComplianceAssessment."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    assessment: ComplianceAssessment = Field(
        ...,
        description="Validated preliminary EU AI Act compliance assessment returned by the LLM.",
    )
    disclaimer: str = Field(
        ...,
        min_length=20,
        max_length=1000,
        description="Fixed non-binding regulatory notice populated deterministically by Python.",
    )
    model: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Gemini model identifier used to generate the assessment.",
    )
    prompt_version: str = Field(
        ...,
        min_length=1,
        max_length=40,
        description="Deterministic version identifier of the system/user prompt template.",
    )
    assessed_at: datetime = Field(
        ...,
        description="Timezone-aware UTC timestamp when the pre-triage completed.",
    )
    latency_ms: int = Field(
        ...,
        ge=0,
        description="End-to-end latency of the LLM call in milliseconds.",
    )
    input_tokens: int | None = Field(
        default=None,
        ge=0,
        description="Prompt token count reported by Gemini, if available.",
    )
    output_tokens: int | None = Field(
        default=None,
        ge=0,
        description="Output candidate token count reported by Gemini, if available.",
    )
    total_tokens: int | None = Field(
        default=None,
        ge=0,
        description="Total token count reported by Gemini, if available.",
    )

    @field_validator("assessed_at")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("assessed_at must be a timezone-aware UTC datetime.")
        return value.astimezone(UTC)
