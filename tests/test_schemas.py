"""Offline unit tests for Pydantic EU AI Act pre-triage contracts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest
from google.genai import _transformers
from pydantic import ValidationError

from financial_knowledge_assistant import (
    AIUseCaseInput,
    ComplianceAssessment,
    TriageResult,
)


class TestAIUseCaseInput:
    """Tests for AIUseCaseInput validation and business rules."""

    def test_valid_minimal_input_without_personal_data(self) -> None:
        use_case = AIUseCaseInput(
            name="  Internal Policy Search Assistant  ",
            description=(
                "  Assists internal compliance analysts by summarizing public regulatory "
                "updates and internal non-personal banking procedures.  "
            ),
            banking_domain="  Internal Compliance  ",
            uses_personal_data=False,
            interprets_legal_or_internal_docs=True,
            decision_autonomy="advisory_only",
        )

        assert use_case.name == "Internal Policy Search Assistant"
        assert use_case.banking_domain == "Internal Compliance"
        assert use_case.personal_data_categories == []
        assert use_case.target_users is None
        assert use_case.output_language == "es"

    def test_valid_input_with_personal_data_and_english_output(self) -> None:
        use_case = AIUseCaseInput(
            name="Retail Creditworthiness Scoring",
            description=(
                "Evaluates synthetic applicant credit profiles to propose a preliminary "
                "approval score for review by an underwriting officer."
            ),
            banking_domain="Retail Credit",
            uses_personal_data=True,
            interprets_legal_or_internal_docs=False,
            decision_autonomy="human_in_the_loop",
            personal_data_categories=["  Income history  ", "Repayment behavior"],
            target_users="  Retail credit underwriting officers  ",
            output_language="en",
        )

        assert use_case.personal_data_categories == ["Income history", "Repayment behavior"]
        assert use_case.target_users == "Retail credit underwriting officers"
        assert use_case.output_language == "en"

    def test_valid_when_uses_personal_data_true_and_categories_empty(self) -> None:
        use_case = AIUseCaseInput(
            name="Card Fraud Alert Prioritization",
            description=(
                "Ranks anomalous card transaction alerts so fraud analysts can inspect "
                "suspicious patterns in near real time."
            ),
            banking_domain="Fraud Prevention",
            uses_personal_data=True,
            interprets_legal_or_internal_docs=False,
            decision_autonomy="human_in_the_loop",
            personal_data_categories=[],
        )

        assert use_case.uses_personal_data is True
        assert use_case.personal_data_categories == []

    def test_rejects_personal_data_categories_when_uses_personal_data_is_false(self) -> None:
        with pytest.raises(ValidationError, match="personal_data_categories must be empty"):
            AIUseCaseInput(
                name="Public Market Digest",
                description=(
                    "Summarizes public macroeconomic bulletins for treasury analysts "
                    "without ingesting any customer information."
                ),
                banking_domain="Treasury",
                uses_personal_data=False,
                interprets_legal_or_internal_docs=False,
                decision_autonomy="advisory_only",
                personal_data_categories=["Contact details"],
            )

    def test_rejects_extra_fields(self) -> None:
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            AIUseCaseInput(
                name="AML Narrative Drafter",
                description=(
                    "Generates draft summaries of synthetic alert timelines for human "
                    "compliance analysts to edit and approve."
                ),
                banking_domain="AML",
                uses_personal_data=True,
                interprets_legal_or_internal_docs=True,
                decision_autonomy="human_in_the_loop",
                unexpected_field="should_fail",  # type: ignore[call-arg]
            )

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("name", "   "),
            ("name", "AI"),
            ("name", "A" * 151),
            ("description", "   "),
            ("description", "Too short desc."),
            ("description", "A" * 3001),
            ("banking_domain", " "),
            ("banking_domain", "A"),
            ("target_users", "   "),
            ("target_users", "A"),
            ("decision_autonomy", "semi_automated"),
            ("output_language", "fr"),
        ],
    )
    def test_rejects_invalid_scalar_fields(self, field_name: str, invalid_value: str) -> None:
        payload: dict[str, object] = {
            "name": "Synthetic Lending Assistant",
            "description": (
                "Supports credit analysts by organizing synthetic financial statements "
                "before manual underwriting review."
            ),
            "banking_domain": "Corporate Banking",
            "uses_personal_data": False,
            "interprets_legal_or_internal_docs": True,
            "decision_autonomy": "advisory_only",
        }
        payload[field_name] = invalid_value

        with pytest.raises(ValidationError):
            AIUseCaseInput.model_validate(payload)

    @pytest.mark.parametrize(
        "invalid_categories",
        [
            [""],
            ["   "],
            ["Credit history", "  credit history  "],
            ["A" * 101],
        ],
    )
    def test_rejects_invalid_personal_data_categories(self, invalid_categories: list[str]) -> None:
        with pytest.raises(ValidationError):
            AIUseCaseInput(
                name="Retail Credit Model",
                description=(
                    "Assesses synthetic retail loan applications with human review before "
                    "issuing any binding decision."
                ),
                banking_domain="Retail Credit",
                uses_personal_data=True,
                interprets_legal_or_internal_docs=False,
                decision_autonomy="human_in_the_loop",
                personal_data_categories=invalid_categories,
            )


class TestComplianceAssessment:
    """Tests for ComplianceAssessment validation, business rules, and JSON schema."""

    def test_valid_minimal_risk_without_risks_or_obligations(self) -> None:
        assessment = ComplianceAssessment(
            risk_level="minimal_risk",
            eu_ai_act_role="deployer",
            confidence_level="high",
            requires_human_review=False,
            rationale=(
                "The tool only summarizes public banking news for internal research and "
                "does not make or influence decisions about natural persons."
            ),
        )

        assert assessment.risk_level == "minimal_risk"
        assert assessment.eu_ai_act_role == "deployer"
        assert assessment.confidence_level == "high"
        assert assessment.requires_human_review is False
        assert assessment.identified_risks == []
        assert assessment.applicable_obligations == []
        assert assessment.information_gaps == []

    def test_valid_limited_risk_with_risks_and_obligations(self) -> None:
        assessment = ComplianceAssessment(
            risk_level="limited_risk",
            eu_ai_act_role="both",
            confidence_level="medium",
            requires_human_review=False,
            rationale=(
                "Customer-facing banking FAQ assistant requires clear disclosure so "
                "users know they are interacting with an AI system."
            ),
            identified_risks=["Users may mistake automated answers for human banking advice"],
            applicable_obligations=[
                "Inform users clearly that they are interacting with an AI system"
            ],
        )

        assert assessment.risk_level == "limited_risk"
        assert assessment.eu_ai_act_role == "both"
        assert len(assessment.identified_risks) == 1
        assert len(assessment.applicable_obligations) == 1

    @pytest.mark.parametrize("risk_level", ["high_risk", "prohibited"])
    def test_valid_high_risk_and_prohibited_assessments(self, risk_level: str) -> None:
        assessment = ComplianceAssessment.model_validate(
            {
                "risk_level": risk_level,
                "eu_ai_act_role": "provider",
                "confidence_level": "medium",
                "requires_human_review": True,
                "rationale": (
                    "  Automated assessment affecting access to essential retail financial "
                    "services requires strict compliance review and governance controls.  "
                ),
                "identified_risks": ["  Potential discriminatory bias in credit access  "],
                "applicable_obligations": [
                    "  Establish risk management, data governance, and human oversight controls  "
                ],
                "information_gaps": ["  Clarify whether a third-party model is fine-tuned  "],
            }
        )

        assert assessment.risk_level == risk_level
        assert assessment.requires_human_review is True
        assert assessment.identified_risks == ["Potential discriminatory bias in credit access"]
        assert assessment.applicable_obligations == [
            "Establish risk management, data governance, and human oversight controls"
        ]
        assert assessment.information_gaps == ["Clarify whether a third-party model is fine-tuned"]

    @pytest.mark.parametrize("risk_level", ["high_risk", "prohibited"])
    def test_high_risk_and_prohibited_require_human_review(self, risk_level: str) -> None:
        with pytest.raises(ValidationError, match="requires_human_review must be True"):
            ComplianceAssessment.model_validate(
                {
                    "risk_level": risk_level,
                    "eu_ai_act_role": "deployer",
                    "confidence_level": "high",
                    "requires_human_review": False,
                    "rationale": (
                        "Automated creditworthiness evaluation impacting consumer access "
                        "to financing."
                    ),
                    "identified_risks": ["Unfair exclusion of creditworthy applicants"],
                    "applicable_obligations": ["Implement formal human oversight controls"],
                }
            )

    @pytest.mark.parametrize("risk_level", ["high_risk", "prohibited"])
    def test_high_risk_and_prohibited_require_non_empty_risks(self, risk_level: str) -> None:
        with pytest.raises(ValidationError, match="identified_risks must contain at least one"):
            ComplianceAssessment.model_validate(
                {
                    "risk_level": risk_level,
                    "eu_ai_act_role": "deployer",
                    "confidence_level": "high",
                    "requires_human_review": True,
                    "rationale": (
                        "Automated creditworthiness evaluation impacting consumer access "
                        "to financing."
                    ),
                    "identified_risks": [],
                    "applicable_obligations": ["Implement formal human oversight controls"],
                }
            )

    @pytest.mark.parametrize("risk_level", ["high_risk", "prohibited"])
    def test_high_risk_and_prohibited_require_non_empty_obligations(self, risk_level: str) -> None:
        with pytest.raises(
            ValidationError, match="applicable_obligations must contain at least one"
        ):
            ComplianceAssessment.model_validate(
                {
                    "risk_level": risk_level,
                    "eu_ai_act_role": "deployer",
                    "confidence_level": "high",
                    "requires_human_review": True,
                    "rationale": (
                        "Automated creditworthiness evaluation impacting consumer access "
                        "to financing."
                    ),
                    "identified_risks": ["Unfair exclusion of creditworthy applicants"],
                    "applicable_obligations": [],
                }
            )

    @pytest.mark.parametrize("risk_level", ["minimal_risk", "limited_risk"])
    def test_non_empty_risks_require_non_empty_obligations(self, risk_level: str) -> None:
        with pytest.raises(ValidationError, match="applicable_obligations must not be empty"):
            ComplianceAssessment.model_validate(
                {
                    "risk_level": risk_level,
                    "eu_ai_act_role": "deployer",
                    "confidence_level": "medium",
                    "requires_human_review": False,
                    "rationale": (
                        "Internal assistant presents minor risk of misinterpreting "
                        "non-binding policy summaries."
                    ),
                    "identified_risks": ["Potential misinterpretation of summarized policy text"],
                    "applicable_obligations": [],
                }
            )

    def test_low_confidence_requires_human_review_and_information_gaps(self) -> None:
        with pytest.raises(
            ValidationError,
            match="requires_human_review must be True when confidence_level is 'low'",
        ):
            ComplianceAssessment(
                risk_level="minimal_risk",
                eu_ai_act_role="deployer",
                confidence_level="low",
                requires_human_review=False,
                rationale=(
                    "Insufficient architectural details to confirm whether personal data "
                    "drives automated customer eligibility."
                ),
                information_gaps=["Confirm whether model scores affect customer eligibility"],
            )

        with pytest.raises(
            ValidationError,
            match="information_gaps must contain at least one item when confidence_level is 'low'",
        ):
            ComplianceAssessment(
                risk_level="minimal_risk",
                eu_ai_act_role="deployer",
                confidence_level="low",
                requires_human_review=True,
                rationale=(
                    "Insufficient architectural details to confirm whether personal data "
                    "drives automated customer eligibility."
                ),
                information_gaps=[],
            )

        valid_low = ComplianceAssessment(
            risk_level="limited_risk",
            eu_ai_act_role="deployer",
            confidence_level="low",
            requires_human_review=True,
            rationale=(
                "Preliminary scope lacks confirmation of whether outputs are shown directly "
                "to retail customers."
            ),
            information_gaps=["Confirm whether end customers interact directly with the assistant"],
        )
        assert valid_low.requires_human_review is True
        assert len(valid_low.information_gaps) == 1

    def test_unclear_role_requires_information_gaps(self) -> None:
        with pytest.raises(
            ValidationError,
            match=(
                "information_gaps must contain at least one item when eu_ai_act_role is 'unclear'"
            ),
        ):
            ComplianceAssessment(
                risk_level="minimal_risk",
                eu_ai_act_role="unclear",
                confidence_level="medium",
                requires_human_review=False,
                rationale=(
                    "Use case description does not clarify whether the bank develops or only "
                    "deploys the underlying model."
                ),
                information_gaps=[],
            )

        valid_unclear = ComplianceAssessment(
            risk_level="minimal_risk",
            eu_ai_act_role="unclear",
            confidence_level="medium",
            requires_human_review=False,
            rationale=(
                "Use case description does not clarify whether the bank develops or only "
                "deploys the underlying model."
            ),
            information_gaps=["Clarify whether the model is built in-house or vendor-supplied"],
        )
        assert valid_unclear.eu_ai_act_role == "unclear"

    def test_rejects_extra_fields(self) -> None:
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            ComplianceAssessment.model_validate(
                {
                    "risk_level": "minimal_risk",
                    "eu_ai_act_role": "deployer",
                    "confidence_level": "high",
                    "requires_human_review": False,
                    "rationale": (
                        "Low-impact internal workflow helper with no customer decisioning."
                    ),
                    "eu_ai_act_references": ["Article 6"],
                }
            )

    @pytest.mark.parametrize(
        "invalid_rationale",
        [
            "",
            "                   ",
            "Too short rationale",
            "R" * 2001,
        ],
    )
    def test_rejects_invalid_rationale(self, invalid_rationale: str) -> None:
        with pytest.raises(ValidationError):
            ComplianceAssessment(
                risk_level="minimal_risk",
                eu_ai_act_role="deployer",
                confidence_level="high",
                requires_human_review=False,
                rationale=invalid_rationale,
            )

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("risk_level", "medium_risk"),
            ("eu_ai_act_role", "importer"),
            ("confidence_level", "certain"),
        ],
    )
    def test_rejects_invalid_enum_literals(self, field_name: str, invalid_value: str) -> None:
        payload: dict[str, object] = {
            "risk_level": "minimal_risk",
            "eu_ai_act_role": "deployer",
            "confidence_level": "high",
            "requires_human_review": False,
            "rationale": "Unsupported enum literal string should fail validation cleanly.",
        }
        payload[field_name] = invalid_value

        with pytest.raises(ValidationError):
            ComplianceAssessment.model_validate(payload)

    @pytest.mark.parametrize(
        "invalid_list",
        [
            [""],
            ["   "],
            ["Risk A", "  risk a  "],
            ["X" * 301],
        ],
    )
    def test_rejects_invalid_list_items_in_assessment_lists(self, invalid_list: list[str]) -> None:
        with pytest.raises(ValidationError):
            ComplianceAssessment(
                risk_level="limited_risk",
                eu_ai_act_role="deployer",
                confidence_level="high",
                requires_human_review=False,
                rationale=(
                    "Customer-facing chatbot requires transparency notice for users interacting "
                    "with AI."
                ),
                identified_risks=invalid_list,
                applicable_obligations=["Disclose AI interaction to end users"],
            )

        with pytest.raises(ValidationError):
            ComplianceAssessment(
                risk_level="limited_risk",
                eu_ai_act_role="deployer",
                confidence_level="high",
                requires_human_review=False,
                rationale=(
                    "Customer-facing chatbot requires transparency notice for users interacting "
                    "with AI."
                ),
                identified_risks=["Lack of transparency in automated chat"],
                applicable_obligations=invalid_list,
            )

        with pytest.raises(ValidationError):
            ComplianceAssessment(
                risk_level="minimal_risk",
                eu_ai_act_role="unclear",
                confidence_level="medium",
                requires_human_review=False,
                rationale=(
                    "Internal assistant requires confirmation of whether the bank builds or "
                    "buys the underlying model."
                ),
                information_gaps=invalid_list,
            )

    def test_json_schema_is_complete_and_compatible_with_google_genai(self) -> None:
        schema = ComplianceAssessment.model_json_schema()

        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False

        expected_fields = {
            "risk_level",
            "eu_ai_act_role",
            "confidence_level",
            "requires_human_review",
            "rationale",
            "identified_risks",
            "applicable_obligations",
            "information_gaps",
        }
        properties = schema["properties"]
        assert set(properties.keys()) == expected_fields

        for field_name in expected_fields:
            description = properties[field_name].get("description")
            assert isinstance(description, str) and len(description.strip()) > 0

        assert set(properties["risk_level"]["enum"]) == {
            "prohibited",
            "high_risk",
            "limited_risk",
            "minimal_risk",
        }
        assert set(properties["eu_ai_act_role"]["enum"]) == {
            "provider",
            "deployer",
            "both",
            "unclear",
        }
        assert set(properties["confidence_level"]["enum"]) == {"high", "medium", "low"}

        genai_schema = _transformers.t_schema(None, ComplianceAssessment)
        assert genai_schema is not None
        assert set(genai_schema.properties.keys()) == expected_fields

    def test_model_validate_json_valid_and_invalid_payloads(self) -> None:
        valid_json = json.dumps(
            {
                "risk_level": "high_risk",
                "eu_ai_act_role": "deployer",
                "confidence_level": "medium",
                "requires_human_review": True,
                "rationale": (
                    "Automated creditworthiness scoring for retail clients falls under "
                    "high-risk banking AI pre-triage criteria."
                ),
                "identified_risks": [
                    "Algorithmic bias in creditworthiness evaluation",
                    "Insufficient explainability of adverse credit decisions",
                ],
                "applicable_obligations": [
                    "Maintain technical documentation and risk management system",
                    "Ensure effective human oversight before final credit decisions",
                ],
                "information_gaps": ["Confirm whether vendor model is retrained on internal data"],
            }
        )

        parsed = ComplianceAssessment.model_validate_json(valid_json)
        assert parsed.risk_level == "high_risk"
        assert parsed.eu_ai_act_role == "deployer"
        assert parsed.confidence_level == "medium"
        assert parsed.requires_human_review is True
        assert len(parsed.identified_risks) == 2
        assert len(parsed.applicable_obligations) == 2
        assert len(parsed.information_gaps) == 1

        invalid_business_rule_json = json.dumps(
            {
                "risk_level": "high_risk",
                "eu_ai_act_role": "deployer",
                "confidence_level": "high",
                "requires_human_review": False,
                "rationale": (
                    "Automated creditworthiness scoring for retail clients falls under "
                    "high-risk banking AI pre-triage criteria."
                ),
                "identified_risks": ["Algorithmic bias in creditworthiness evaluation"],
                "applicable_obligations": ["Ensure effective human oversight"],
                "information_gaps": [],
            }
        )
        with pytest.raises(ValidationError, match="requires_human_review must be True"):
            ComplianceAssessment.model_validate_json(invalid_business_rule_json)


class TestTriageResult:
    """Tests for the deterministic Python-populated TriageResult wrapper."""

    def test_valid_triage_result_with_tokens_and_utc_normalization(self) -> None:
        assessment = ComplianceAssessment(
            risk_level="minimal_risk",
            eu_ai_act_role="deployer",
            confidence_level="high",
            requires_human_review=False,
            rationale=(
                "Internal summarizer of public macroeconomic bulletins with no impact on "
                "natural persons."
            ),
        )
        madrid_tz = timezone(timedelta(hours=1))
        local_time = datetime(2026, 12, 28, 18, 0, 0, tzinfo=madrid_tz)

        result = TriageResult(
            assessment=assessment,
            disclaimer=(
                "Important notice: this output is a preliminary informational pre-triage "
                "assessment and not binding legal advice."
            ),
            model="gemini-3.5-flash-lite",
            prompt_version="v1",
            assessed_at=local_time,
            latency_ms=412,
            input_tokens=310,
            output_tokens=145,
            total_tokens=455,
        )

        assert result.assessed_at.tzinfo == UTC
        assert result.assessed_at.hour == 17
        assert result.latency_ms == 412
        assert result.total_tokens == 455

    def test_valid_triage_result_with_optional_none_tokens(self) -> None:
        assessment = ComplianceAssessment(
            risk_level="minimal_risk",
            eu_ai_act_role="deployer",
            confidence_level="high",
            requires_human_review=False,
            rationale=(
                "Internal summarizer of public macroeconomic bulletins with no impact on "
                "natural persons."
            ),
        )

        result = TriageResult(
            assessment=assessment,
            disclaimer=(
                "Aviso importante: pre-evaluación informativa preliminar, no constituye "
                "asesoramiento legal vinculante."
            ),
            model="gemini-3.5-flash-lite",
            prompt_version="v1",
            assessed_at=datetime.now(UTC),
            latency_ms=0,
        )

        assert result.input_tokens is None
        assert result.output_tokens is None
        assert result.total_tokens is None

    def test_rejects_naive_datetime_and_negative_metrics(self) -> None:
        assessment = ComplianceAssessment(
            risk_level="minimal_risk",
            eu_ai_act_role="deployer",
            confidence_level="high",
            requires_human_review=False,
            rationale=(
                "Internal summarizer of public macroeconomic bulletins with no impact on "
                "natural persons."
            ),
        )

        with pytest.raises(ValidationError, match="timezone-aware UTC datetime"):
            TriageResult(
                assessment=assessment,
                disclaimer=(
                    "Aviso importante: pre-evaluación informativa preliminar, no constituye "
                    "asesoramiento legal vinculante."
                ),
                model="gemini-3.5-flash-lite",
                prompt_version="v1",
                assessed_at=datetime(2026, 12, 28, 17, 0, 0),
                latency_ms=100,
            )

        with pytest.raises(ValidationError):
            TriageResult(
                assessment=assessment,
                disclaimer=(
                    "Aviso importante: pre-evaluación informativa preliminar, no constituye "
                    "asesoramiento legal vinculante."
                ),
                model="gemini-3.5-flash-lite",
                prompt_version="v1",
                assessed_at=datetime.now(UTC),
                latency_ms=-1,
            )
