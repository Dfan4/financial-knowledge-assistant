"""Core package for the Financial Knowledge Assistant (EU AI Act pre-triage)."""

from financial_knowledge_assistant.client import GeminiTriageClient
from financial_knowledge_assistant.config import DEFAULT_GEMINI_MODEL, GeminiSettings
from financial_knowledge_assistant.exceptions import (
    ConfigurationError,
    InvalidAssessmentError,
    TransientLLMError,
    TriageError,
)
from financial_knowledge_assistant.prompts import PROMPT_VERSION
from financial_knowledge_assistant.schemas import (
    AIUseCaseInput,
    ComplianceAssessment,
    ConfidenceLevel,
    DecisionAutonomy,
    EuAiActRole,
    OutputLanguage,
    RiskLevel,
    TriageResult,
)

__all__ = [
    "AIUseCaseInput",
    "ComplianceAssessment",
    "ConfidenceLevel",
    "ConfigurationError",
    "DEFAULT_GEMINI_MODEL",
    "DecisionAutonomy",
    "EuAiActRole",
    "GeminiSettings",
    "GeminiTriageClient",
    "InvalidAssessmentError",
    "OutputLanguage",
    "PROMPT_VERSION",
    "RiskLevel",
    "TransientLLMError",
    "TriageError",
    "TriageResult",
]
