\---

name: plan-feature

description: Usar antes de implementar cualquier funcionalidad nueva, módulo o cambio de arquitectura. Ejecuta una entrevista breve de requisitos, genera una especificación corta con criterios de prueba y espera aprobación humana antes de escribir código.

\---



\# Protocolo de Planificación (Spec-Driven)



No escribas ni modifiques código hasta completar estas 3 fases en orden.



\## Fase 1 — Entrevista de requisitos (Grilling)

Haz entre 3 y 5 preguntas concretas al usuario para eliminar ambigüedades:

1\. Objetivo funcional y qué queda explícitamente \*\*fuera de alcance\*\*.

2\. Casos límite y comportamiento esperado ante errores o datos incompletos.

3\. Restricciones de seguridad, privacidad y trazabilidad (solo datos públicos o sintéticos, sin secretos, requisitos de auditoría).



No asumas respuestas: espera a que el usuario conteste.



\## Fase 2 — Mini-Spec y desglose

Con las respuestas, presenta un plan conciso (máximo 1 página) con:

\- \*\*Arquitectura y contratos:\*\* entradas, salidas y flujo de datos.

\- \*\*Archivos afectados:\*\* lista exacta de archivos a crear o modificar.

\- \*\*Plan de verificación:\*\* qué tests reales (`pytest`) o comandos demostrarán que funciona.

\- \*\*Pasos pequeños:\*\* 2 a 4 tareas atómicas en orden de ejecución.



\## Fase 3 — Puerta de aprobación (Gate)

Detente explícitamente y pregunta: \*"¿Apruebas este plan para pasar a implementación?"\*.

No toques ningún archivo de código hasta recibir confirmación explícita.

