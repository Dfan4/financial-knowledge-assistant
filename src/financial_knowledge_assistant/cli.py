"""Manual CLI entrypoint for running a synthetic EU AI Act pre-triage locally."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from pydantic import ValidationError

from financial_knowledge_assistant.client import GeminiTriageClient
from financial_knowledge_assistant.config import GeminiSettings
from financial_knowledge_assistant.exceptions import TriageError
from financial_knowledge_assistant.schemas import AIUseCaseInput, OutputLanguage

DEFAULT_SAMPLE_USE_CASE: dict[str, object] = {
    "name": "Synthetic Retail Creditworthiness Assistant",
    "description": (
        "Evaluates synthetic retail loan applicant profiles using historical repayment "
        "patterns to generate a preliminary creditworthiness score reviewed by a human "
        "underwriting officer before any lending decision is issued."
    ),
    "banking_domain": "Retail Credit",
    "uses_personal_data": True,
    "interprets_legal_or_internal_docs": False,
    "decision_autonomy": "human_in_the_loop",
    "personal_data_categories": ["Synthetic income bracket", "Synthetic repayment history"],
    "target_users": "Retail credit underwriting officers",
    "output_language": "es",
}


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="python -m financial_knowledge_assistant.cli",
        description=(
            "Run a manual EU AI Act preliminary compliance pre-triage using Gemini "
            "Structured Outputs (synthetic or public use cases only)."
        ),
    )
    parser.add_argument(
        "--input",
        dest="input_path",
        type=Path,
        default=None,
        help="Optional path to a UTF-8 JSON file matching AIUseCaseInput.",
    )
    parser.add_argument(
        "--lang",
        dest="output_language",
        choices=("es", "en"),
        default=None,
        help="Output language for free-text fields and disclaimer ('es' or 'en').",
    )
    return parser


def _write_utf8_line(stream: TextIO, text: str) -> None:
    """Write text safely as UTF-8, avoiding Windows PowerShell 5.1 encoding errors."""
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

    line = f"{text}\n"
    try:
        stream.write(line)
        stream.flush()
    except UnicodeEncodeError:
        raw_buffer = getattr(stream, "buffer", None)
        if raw_buffer is not None:
            raw_buffer.write(line.encode("utf-8", errors="replace"))
            raw_buffer.flush()
        else:
            stream.write(line.encode("ascii", errors="backslashreplace").decode("ascii"))
            stream.flush()


def _load_use_case(
    *,
    input_path: Path | None,
    output_language: OutputLanguage | None,
) -> AIUseCaseInput:
    if input_path is None:
        payload = dict(DEFAULT_SAMPLE_USE_CASE)
    else:
        raw_content = input_path.read_text(encoding="utf-8")
        loaded = json.loads(raw_content)
        if not isinstance(loaded, dict):
            raise ValueError("Input JSON file must contain a JSON object.")
        payload = loaded

    if output_language is not None:
        payload["output_language"] = output_language

    return AIUseCaseInput.model_validate(payload)


def main(
    argv: Sequence[str] | None = None,
    *,
    settings_loader: Callable[[], GeminiSettings] | None = None,
    client_factory: Callable[[GeminiSettings], GeminiTriageClient] = GeminiTriageClient,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Execute the CLI and return a POSIX exit code."""
    out_stream = stdout or sys.stdout
    err_stream = stderr or sys.stderr
    args = build_parser().parse_args(argv)

    try:
        use_case = _load_use_case(
            input_path=args.input_path,
            output_language=args.output_language,
        )
        settings = (
            settings_loader()
            if settings_loader is not None
            else GeminiSettings.from_env(load_dotenv_file=True)
        )
        client = client_factory(settings)
        result = client.assess(use_case)
    except (TriageError, ValidationError, OSError, ValueError, json.JSONDecodeError) as exc:
        _write_utf8_line(err_stream, f"Error: {exc}")
        return 1

    pretty_json = json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False)
    _write_utf8_line(out_stream, pretty_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
