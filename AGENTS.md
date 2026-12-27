# AGENTS.md — Reglas permanentes del repositorio

## 1. Contexto del proyecto y límites de cumplimiento

`financial-knowledge-assistant` es un asistente evolutivo de **pre-triaje regulatorio sobre el EU AI Act (Reglamento UE 2024/1689)** diseñado para iniciativas de inteligencia artificial en banca y servicios financieros.

- **Evolución planificada por etapas:**
  - **Semana 5 (actual):** núcleo de pre-triaje con Gemini (`google-genai`) y contratos tipados en Pydantic.
  - **Semanas futuras:** almacenamiento vectorial con Neon (`pgvector`), RAG sobre corpus regulatorio público, evaluación automatizada, agentes especializados, exposición vía FastAPI y empaquetado con Docker.
- **Fuentes de datos:** utilizar únicamente **documentación 100 % pública** (texto oficial del Reglamento UE 2024/1689, guías públicas de autoridades europeas y ejemplos sintéticos).
- **Límites estrictos:** nunca incorporar datos confidenciales, información de clientes ni secretos corporativos. Las salidas del asistente son **pre-evaluaciones informativas** y nunca constituyen asesoramiento legal vinculante ni dictamen formal de cumplimiento.

---

## 2. Pedagogía obligatoria

Antes de aplicar cualquier cambio relevante de arquitectura, código o configuración, el agente debe explicar brevemente en español claro:

1. **Qué** va a hacer.
2. **Por qué** se diseña de esa manera.
3. **Qué riesgo evita** (técnico, operativo o de cumplimiento).

Mantén las explicaciones directas, claras y sin sobrecargar de jerga innecesaria.

---

## 3. Protocolo de autonomía

- **Ejecución autónoma:** realiza sin pedir permiso intermedio las tareas mecánicas y repetitivas (boilerplate, formateo, linting, ejecución de tests, ajustes de documentación interna).
- **Puntos de parada obligatorios (detenerse y pedir confirmación):**
  1. **Arquitectura inicial de cada Issue:** presentar el diseño breve antes de empezar a implementar.
  2. **Decisiones de negocio o alcance:** cambios en criterios funcionales, alcance regulatorio o dependencias relevantes.
  3. **Acciones externas y publicación:** cualquier acción en interfaces externas (GitHub, consolas cloud) y siempre antes de ejecutar `git push` o abrir un Pull Request.

---

## 4. Estándares técnicos estrictos

- **Seguridad y secretos:**
  - **Nunca** leer, imprimir, registrar en logs ni versionar `.env` ni claves API reales.
  - Usar `.env.example` únicamente con valores ficticios de plantilla.
- **SDK de Gemini:**
  - Usar **siempre** el SDK oficial `google-genai`.
  - **Prohibido** usar el SDK legado `google-generativeai`.
- **Calidad y pruebas obligatorias:**
  - Todo código nuevo debe incluir **tests offline con `pytest` usando mocks** (sin llamadas reales de red por defecto).
  - Ninguna tarea se considera terminada sin pasar:
    - `ruff check .`
    - `ruff format --check .`
    - `pytest -q`
  - En Windows, invocar las herramientas a través del intérprete del entorno virtual (`.venv/Scripts/python -m ruff ...` y `.venv/Scripts/python -m pytest -q`, o `python -m ...` si el entorno ya está activado) para evitar bloqueos de ejecutables.
- **Control estricto de alcance (cero sobre-ingeniería):**
  - **Prohibido** añadir dependencias, infraestructura o capas correspondientes a semanas futuras (nada de `pgvector`, `FastAPI`, `LangChain` ni `Docker`) hasta que se aborde explícitamente su semana/Issue.
- **Flujo Git obligatorio:**
  - **Nunca** desarrollar funcionalidades directamente en `main`.
  - Crear siempre una rama `feat/<issue>-<slug>` vinculada a su Issue correspondiente.ç
- Antes de implementar cualquier funcionalidad nueva o cambio de arquitectura, aplica la skill `.agents/skills/plan-feature/SKILL.md` y espera aprobación antes de escribir código.
  - Vincular cada Pull Request al Issue con `Closes #N` y ejecutar la skill `pre-pr` antes de proponer el `git push`.
