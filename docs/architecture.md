# Arquitectura del núcleo de pre-triaje (Semana 5)

Este documento describe el diseño de la primera etapa funcional de `financial-knowledge-assistant`: un núcleo determinista de pre-triaje regulatorio sobre el **EU AI Act (Reglamento UE 2024/1689)** usando **Gemini (`google-genai`)** con **Structured Outputs** y validación estricta en **Pydantic v2**.

## Flujo de datos

```mermaid
flowchart LR
    A["AIUseCaseInput (Pydantic)"] --> B["prompts.py (system + user prompt)"]
    B --> C["GeminiTriageClient (google-genai)"]
    C -->|"response_schema=ComplianceAssessment, temperature=0.0"| D["Gemini API"]
    D -->|"JSON estructurado"| E["ComplianceAssessment.model_validate_json()"]
    E --> F["TriageResult (envolvente Python determinista)"]
```

## Separación de responsabilidades

| Módulo | Responsabilidad |
| :--- | :--- |
| `schemas.py` | Contratos tipados `AIUseCaseInput`, `ComplianceAssessment` y `TriageResult` con reglas cruzadas de consistencia regulatoria (`extra="forbid"`). |
| `exceptions.py` | Jerarquía tipada (`TriageError`, `ConfigurationError`, `TransientLLMError`, `InvalidAssessmentError`) para fallos controlados. |
| `config.py` | `GeminiSettings` con `SecretStr`, modelo por defecto alineado con `.env.example` (`gemini-3.5-flash-lite`) y carga opt-in de `.env` (`load_dotenv_file=False` por defecto). |
| `prompts.py` | `PROMPT_VERSION`, avisos legales fijos (`DISCLAIMERS` en `es`/`en`) y constructores de prompt que prohíben citar artículos concretos o emitir asesoramiento legal vinculante. |
| `client.py` | `GeminiTriageClient` con reintentos acotados (máx. 3) y backoff exponencial **solo** ante errores transitorios (`429`, `503` o red), fallo inmediato ante respuestas vacías/bloqueadas o `ValidationError`, y sanitización estricta de credenciales. |
| `cli.py` | Punto de entrada manual (`python -m financial_knowledge_assistant.cli`) con caso bancario sintético integrado, `--input`, `--lang` y salida UTF-8 segura en Windows PowerShell 5.1. |

## Garantías de cumplimiento, seguridad y trazabilidad

1. **Separación LLM vs. Python:** el modelo solo genera `ComplianceAssessment`. El aviso legal no vinculante (`disclaimer`), `model`, `prompt_version`, `assessed_at` (UTC), `latency_ms` y el uso de tokens (`input_tokens`, `output_tokens`, `total_tokens`) se rellenan siempre en Python dentro de `TriageResult`.
2. **Sin auto-corrección silenciosa:** si el JSON devuelto por el modelo incumple alguna regla de negocio (por ejemplo, `high_risk` o `confidence_level == "low"` sin `requires_human_review=True`), el cliente falla con `InvalidAssessmentError` adjuntando solo un resumen sanitizado de los campos afectados.
3. **Higiene de logs y credenciales:** el sanitizador redacta tanto el valor exacto de `GEMINI_API_KEY` como patrones habituales (`AIza...`, `key=...`, cabeceras de clave). Nunca se registran la descripción de entrada ni el JSON crudo en logs de error.
4. **Aislamiento de pruebas:** `load_dotenv()` nunca se ejecuta al importar módulos; solo se invoca de forma explícita en el CLI. La suite `pytest` es 100 % offline con mocks.

## Fuera de alcance en Semana 5

Quedan deliberadamente fuera de esta etapa: embeddings, `pgvector`, RAG sobre normativa, citas a artículos concretos del EU AI Act, agentes especializados, FastAPI y Docker.
