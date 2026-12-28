# Financial Knowledge Assistant — EU AI Act Pre-Triage

Asistente evolutivo de **pre-triaje regulatorio sobre el EU AI Act (Reglamento UE 2024/1689)** diseñado para equipos de tecnología, producto y riesgo en **servicios financieros y banca**, construido exclusivamente con **documentación 100 % pública**.

> **Aviso importante (no es asesoramiento legal):**
> Esta herramienta genera **pre-evaluaciones informativas** para apoyar el análisis inicial de casos de uso de IA. No constituye asesoramiento legal vinculante ni sustituye la revisión formal de los equipos de Cumplimiento, Riesgos o Asesoría Jurídica. No introduzcas nunca datos confidenciales ni información personal de clientes.

---

## Propósito de negocio

Ayudar a clasificar de forma preliminar iniciativas de IA en banca frente a las categorías de riesgo y obligaciones principales del **Reglamento (UE) 2024/1689 (EU AI Act)**, acelerando el triaje inicial con salidas estructuradas, trazables y repetibles antes de escalar a revisión jurídica especializada.

---

## Mapa de evolución del proyecto

El proyecto se construye de forma incremental, evitando añadir complejidad o infraestructura antes de su etapa correspondiente:

| Etapa | Enfoque principal | Estado |
| :--- | :--- | :--- |
| **Semana 5** | Gobernanza del repositorio + núcleo de pre-triaje con **Gemini (`google-genai`)**, contratos **Pydantic**, CLI manual, tests offline y CI | **Completado** |
| **Etapas futuras** | Base de conocimiento vectorial con **Neon (`pgvector`)** y **RAG** sobre normativa pública del EU AI Act | Planificado |
| **Etapas futuras** | **Evaluación sistemática** de calidad/fidelidad y arquitectura de **agentes** especializados | Planificado |
| **Etapas futuras** | Exposición mediante **FastAPI** y empaquetado reproducible con **Docker** | Planificado |

---

## Uso rápido en local (Semana 5)

1. Crea tu archivo `.env` local a partir de `.env.example` y añade tu `GEMINI_API_KEY` (modelo por defecto: `gemini-3.5-flash-lite`; nunca subas `.env` al repositorio).
2. Instala el paquete y dependencias de desarrollo en tu entorno virtual:
   ```powershell
   .venv/Scripts/python -m pip install -e ".[dev]"
   ```
3. Ejecuta una prueba manual de pre-triaje con el caso bancario sintético integrado:
   ```powershell
   .venv/Scripts/python -m financial_knowledge_assistant.cli --lang es
   ```
   También puedes pasar un caso sintético en JSON con `--input ruta/al/caso.json` o elegir salida en inglés con `--lang en`.

## Calidad y pruebas offline

Todas las pruebas automatizadas se ejecutan 100 % offline con mocks (sin llamadas a red ni lectura de `.env`):

```powershell
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m pytest -q
```

Consulta [docs/architecture.md](docs/architecture.md) para ver el diagrama de flujo y la separación de responsabilidades del núcleo de pre-triaje.
