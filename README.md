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
| **Semana 5** | Gobernanza del repositorio + núcleo de pre-triaje con **Gemini (`google-genai`)** y contratos estructurados en **Pydantic** + tests offline | **En curso** |
| **Etapas futuras** | Base de conocimiento vectorial con **Neon (`pgvector`)** y **RAG** sobre normativa pública del EU AI Act | Planificado |
| **Etapas futuras** | **Evaluación sistemática** de calidad/fidelidad y arquitectura de **agentes** especializados | Planificado |
| **Etapas futuras** | Exposición mediante **FastAPI** y empaquetado reproducible con **Docker** | Planificado |

---

## Estado actual (Semana 5 en curso)

- **Capa de gobernanza inicializada:**
  - `.gitignore` blindado para Python, Windows y proyectos GenAI.
  - `.env.example` con plantilla pública de variables (`GEMINI_API_KEY`, `GEMINI_MODEL`).
  - `AGENTS.md` con reglas de cumplimiento, estándares técnicos y protocolo de trabajo.
  - `.agents/skills/pre-pr/SKILL.md` con la lista de verificación determinista previa a cada Pull Request.
- **Próximo paso:** implementar el núcleo de pre-triaje de la Semana 5 en ramas de funcionalidad (`feat/<issue>-<slug>`) vinculadas a sus Issues.
