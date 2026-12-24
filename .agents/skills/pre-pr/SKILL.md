---
name: pre-pr
description: >-
  Checklist determinista de calidad y seguridad previo a un Pull Request.
  Usar antes de hacer git push o abrir un PR en cualquier rama de trabajo
  para validar archivos ignorados, ejecutar ruff y pytest (compatibles con
  Windows), revisar el diff y redactar el cuerpo del PR con Closes #N.
---

# Pre-PR Quality & Safety Gate

Ejecuta estos 5 pasos en orden antes de proponer `git push` o abrir un Pull Request. No te saltes ningún paso y detente si alguna validación falla.

## Paso 1: Verificación de secretos y archivos del sistema

Comprueba que `.env` y `desktop.ini` están cubiertos por `.gitignore` y que ninguno se encuentra en staging ni sin seguimiento:

```powershell
git check-ignore -v .env desktop.ini
git status --short
git diff --cached --name-only
```

- **Condición de éxito:** `.env` y `desktop.ini` deben coincidir con reglas de exclusión en `.gitignore` y **no** pueden aparecer en `git status --short` ni en `git diff --cached --name-only`.
- **Prohibido:** nunca abras ni imprimas el contenido de `.env` ni de ningún archivo con credenciales.

## Paso 2: Linting y verificación de formato con Ruff

En Windows, ejecuta siempre `ruff` a través del módulo de Python del entorno virtual para evitar bloqueos de ejecutables:

- Si el entorno virtual **no** está activado:
  ```powershell
  .venv/Scripts/python -m ruff check .
  .venv/Scripts/python -m ruff format --check .
  ```
- Si el entorno virtual **ya** está activado (o en Linux/macOS):
  ```powershell
  python -m ruff check .
  python -m ruff format --check .
  ```

- **Condición de éxito:** ambos comandos deben finalizar con código de salida `0`. Si existen errores de formato o lint, corrígelos antes de continuar.

## Paso 3: Suite de pruebas offline con Pytest

Ejecuta las pruebas unitarias offline (con mocks, sin llamadas reales de red):

- Si el entorno virtual **no** está activado:
  ```powershell
  .venv/Scripts/python -m pytest -q
  ```
- Si el entorno virtual **ya** está activado (o en Linux/macOS):
  ```powershell
  python -m pytest -q
  ```

- **Condición de éxito:** todos los tests pasan con código de salida `0`.

## Paso 4: Revisión del estado del repositorio y alcance del cambio

Inspecciona los archivos modificados y el resumen de cambios para confirmar que no hay cambios fuera del alcance del Issue ni dependencias de semanas futuras:

```powershell
git status --short
git diff --stat
```

## Paso 5: Redacción del cuerpo del Pull Request (SIN ejecutar `git push`)

Prepara y muestra al usuario una propuesta de cuerpo de Pull Request lista para copiar/usar, incluyendo:

1. **Referencia al Issue:** `Closes #N` (sustituyendo `N` por el número real del Issue).
2. **Resumen:** qué cambia, por qué se diseñó así y qué riesgo evita.
3. **Checklist de calidad verificado:**
   - [ ] `.env` y `desktop.ini` verificados como ignorados y ausentes del staging.
   - [ ] `ruff check .` y `ruff format --check .` aprobados.
   - [ ] `pytest -q` offline (con mocks) aprobado.
   - [ ] Sin dependencias ni capas fuera del alcance de la semana actual.

**Regla de parada obligatoria:** **NO ejecutes `git push`** ni crees el PR en GitHub hasta recibir confirmación explícita del usuario.
