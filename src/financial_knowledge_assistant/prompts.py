"""Prompt builders and deterministic non-binding disclaimers for EU AI Act pre-triage."""

from __future__ import annotations

from financial_knowledge_assistant.schemas import AIUseCaseInput, OutputLanguage

PROMPT_VERSION = "v1"

DISCLAIMERS: dict[OutputLanguage, str] = {
    "es": (
        "Aviso importante: esta salida es una pre-evaluación informativa preliminar sobre el "
        "EU AI Act (Reglamento UE 2024/1689). No constituye asesoramiento legal vinculante ni "
        "sustituye la revisión formal de Cumplimiento, Riesgos o Asesoría Jurídica."
    ),
    "en": (
        "Important notice: this output is a preliminary informational pre-triage assessment "
        "under the EU AI Act (Regulation (EU) 2024/1689). It does not constitute binding legal "
        "advice and does not replace formal review by Compliance, Risk, or Legal teams."
    ),
}

_LANGUAGE_NAMES: dict[OutputLanguage, str] = {
    "es": "Spanish",
    "en": "English",
}


def get_disclaimer(language: OutputLanguage) -> str:
    """Return the fixed deterministic non-binding disclaimer in the requested language."""
    return DISCLAIMERS[language]


def build_system_instruction(language: OutputLanguage) -> str:
    """Build the system instruction for structured EU AI Act pre-triage."""
    target_language = _LANGUAGE_NAMES[language]
    return (
        "You are an EU AI Act (Regulation (EU) 2024/1689) preliminary compliance pre-triage "
        "assistant for banking and financial services initiatives.\n"
        "Your output is strictly an informational preliminary triage, never binding legal advice.\n"
        "Rules:\n"
        "1. Return ONLY a JSON object matching the required response schema.\n"
        "2. Keep all JSON keys and closed enum values ('risk_level', 'eu_ai_act_role', "
        "'confidence_level') strictly in English.\n"
        f"3. Write all free-text fields ('rationale', 'identified_risks', "
        f"'applicable_obligations', 'information_gaps') concisely in {target_language}.\n"
        "4. Do NOT cite specific EU AI Act article numbers, annex numbers, or recitals.\n"
        "5. Enforce regulatory consistency: if 'risk_level' is 'high_risk' or 'prohibited', "
        "set 'requires_human_review' to true and provide non-empty 'identified_risks' and "
        "'applicable_obligations'. Whenever 'identified_risks' is non-empty, "
        "'applicable_obligations' must also be non-empty.\n"
        "6. If 'confidence_level' is 'low', set 'requires_human_review' to true and list at "
        "least one concrete gap in 'information_gaps'. If 'eu_ai_act_role' is 'unclear', "
        "list at least one concrete gap in 'information_gaps'.\n"
        "7. Keep list items distinct, concise, and free of duplicates."
    )


def build_user_prompt(use_case: AIUseCaseInput) -> str:
    """Serialize an AIUseCaseInput into a clean structured prompt for Gemini."""
    categories = (
        ", ".join(use_case.personal_data_categories)
        if use_case.personal_data_categories
        else "None specified"
    )
    target_users = use_case.target_users or "Not specified"

    return (
        "Perform a preliminary EU AI Act compliance pre-triage for the following banking AI "
        "initiative:\n"
        f"- Initiative name: {use_case.name}\n"
        f"- Banking domain: {use_case.banking_domain}\n"
        f"- Description: {use_case.description}\n"
        f"- Uses personal data: {use_case.uses_personal_data}\n"
        f"- Personal data categories: {categories}\n"
        f"- Interprets legal or internal documents: "
        f"{use_case.interprets_legal_or_internal_docs}\n"
        f"- Decision autonomy: {use_case.decision_autonomy}\n"
        f"- Target users: {target_users}\n"
        f"- Requested free-text output language: {use_case.output_language}"
    )
