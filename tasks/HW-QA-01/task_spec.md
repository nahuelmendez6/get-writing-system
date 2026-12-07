# Task Specification: HW-QA-01 — Benchmark Pedagógico de Ejercicios con Docentes

## 1. Metadata
- **Task ID**: `HW-QA-01`
- **Backlog Reference**: `HW-QA-01` (FASE 2 — TAREA 2.3 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `ai_service` (`ai_service/app/evals/homework_benchmark.py`, `ai_service/evals/run_homework_benchmark.py`, `ai_service/app/graphs/homework_generator/`, `ai_service/tests/unit/test_homework_benchmark_regression.py`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular: sin alterar el módulo de Writing ni el benchmark B2/C1)
  - `HW-PRINCIPLE-1.2` (Desacoplamiento: lectura directa del JSON de seed GET 3 sin importar código de `backend/`)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores: validación de arquetipos cerrados en los 9 packs)
  - `HW-PRINCIPLE-1.5` (Cero PII y privacidad de bandas: avisos de uso exclusivo docente en reportes de calibración)
  - `HW-QA-01` (Benchmark pedagógico sobre 3 semanas reales de GET 3 × 3 bandas, exportación HTML/Markdown para docentes, métricas de calidad y batería de regresión congelada)
  - `BE-14` (Medición de coste medio por pack en EUR y USD)
- **Author**: Planner Agent
- **Date**: `2026-12-07`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir la infraestructura de calibración pedagógica y regresión automatizada para el generador de deberes (`homework_generator_graph`) antes de pasar al player infantil (**HW FASE 3**):

1. **Lote de calibración de 3 semanas reales de GET 3 × 3 bandas (`support`, `core`, `plus`)**:
   - **Semana A**: `GET3-U2` + `GET3-BM1` (Shop Talk: peticiones, ofertas, números 100–1.000) + SRS reciclado (`GET3-U5-GRAM-CAN-ABILITY`, `GET3-U1-VOCAB-SUBJECTS`).
   - **Semana B**: `GET3-U4` + `GET3-BM2` (Jobs and Duties: `have to`, `mustn't` vs `don't have to`, `Why/Because`, médico) + SRS reciclado (`GET3-U1-GRAM-FREQ`, `GET3-BM1-REQUESTS-OFFERS`).
   - **Semana C**: `GET3-BM4` (Story Time: verbos regulares/irregulares, conectores, Movers Part 5) + SRS reciclado (`GET3-U7-GRAM-PAST-REGULAR`, `GET3-U8-GRAM-PAST-IRREGULAR`, `GET3-BM2-HAVE-TO-DUTIES`).
2. **Script CLI `ai_service/evals/run_homework_benchmark.py`** y motor tipado `ai_service/app/evals/homework_benchmark.py`:
   - Genera los 9 packs (`3 semanas × 3 bandas`, configurable por `--weeks`, `--bands`, `--pack-type`, `--exercise-count`).
   - Mide los KPIs exigidos por `HW-QA-01`:
     - Tasa de ejercicios aprobables sin edición (**objetivo ≥ 90 %**).
     - Tasa de errores pedagógicos / fuera de nivel (**objetivo < 5 %**).
     - Coste medio por pack en EUR y USD (real + proyección a tarifa `gemini-3.5-flash` cuando se ejecuta en modo offline `mock`).
     - Diferenciación verificada entre bandas `support`, `core` y `plus`.
   - Soporta ingesta opcional de hoja de revisión humana docente (`--teacher-review <archivo.json>`) para computar la aprobación real del equipo de GET 3 frente a los umbrales ≥ 90 % y < 5 %.
   - Exporta artefactos legibles y listos para revisión rápida docente en **HTML** (autocontenido, imprimible, escapado XSS, con badges de banda solo docente y casillas de valoración), **Markdown** y **JSON**.
3. **Ajuste de calibración en `homework_generator`**:
   - Priorizar `few_shot_examples` por banda solicitada (`support` / `core` / `plus`) en `mock_generator.py` y preservar historias completas de Cambridge Movers Part 5 (`ShortTextClozeExercise.prompt`) dentro del límite `max_cloze_chars` en `guardrails.py`.
4. **Batería de tests de regresión automatizados congelada** (`ai_service/tests/unit/test_homework_benchmark_regression.py`) para proteger futuras versiones de prompt (`PROMPT_VERSION`).

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Alignment
- **`backend/app/homework/seeds/get3_curriculum.json` (`HW-DATA-01`)**: contiene ya las 12 unidades y 35 ítems reales de GET 3 con sus `few_shot_examples` etiquetados por banda (`support | core | plus`), `common_traps`, `scaffolding_rules` y `recycles_item_codes`. Se lee como fichero JSON puro por ruta (cero import de `backend`).
- **`ai_service/app/graphs/homework_generator/` (`HW-AI-02`)**: provee `run_homework_generator_pipeline`, `validate_deterministic_rules`, `validate_pedagogical_guardrails` y `PROMPT_VERSION = "hw_gen_v1.0"`.
- **Observación detectada durante el análisis previo**: en `GET3-BM4-MOVERS-PART5-STORY`, el pasaje de lectura Movers Part 5 reside en `prompt` (429 caracteres), superando el límite genérico `max_prompt_chars = 240` para `age_max = 10`. Se ajustará `guardrails.py` y `mock_generator.py` para aplicar `max_cloze_chars` (700 caracteres en GET 3) a `ShortTextClozeExercise.prompt`, preservando íntegro el relato sin relajar el límite de 240 caracteres en el resto de arquetipos.

### 3.2. Pre-requisite Tasks
- `HW-DATA-01` (`COMPLETED`)
- `HW-AI-02` (`COMPLETED`)

---

## 4. Implementation Details

### 4.1. Calibration Engine (`ai_service/app/evals/homework_benchmark.py`)
- Constantes de calidad:
  - `TARGET_MIN_APPROVAL_RATE_PCT = 90.0`
  - `TARGET_MAX_PEDAGOGICAL_ERROR_RATE_PCT = 5.0`
  - `PROJECTED_PRODUCTION_MODEL = "gemini-3.5-flash"`
- Definición canónica `CALIBRATION_WEEKS`:
  - `week_a`: `"Semana A — Shop Talk (GET3-U2 + GET3-BM1)"`, unidades `("GET3-U2", "GET3-BM1")`, SRS de respaldo `("GET3-U5-GRAM-CAN-ABILITY", "GET3-U1-VOCAB-SUBJECTS")`.
  - `week_b`: `"Semana B — Jobs and Duties (GET3-U4 + GET3-BM2)"`, unidades `("GET3-U4", "GET3-BM2")`, SRS de respaldo `("GET3-U1-GRAM-FREQ", "GET3-BM1-REQUESTS-OFFERS")`.
  - `week_c`: `"Semana C — Story Time & Movers Part 5 (GET3-BM4)"`, unidades `("GET3-BM4",)`, SRS de respaldo `("GET3-U7-GRAM-PAST-REGULAR", "GET3-U8-GRAM-PAST-IRREGULAR", "GET3-BM2-HAVE-TO-DUTIES")`.
- Esquemas Pydantic v2 estrictos (`BenchmarkExerciseAudit`, `BenchmarkPackResult`, `BandDifferentiationMetrics`, `TeacherReviewVerdict`, `HomeworkBenchmarkReport`):
  - Cada ejercicio se audita automáticamente (validación determinista, guardrail pedagógico, cobertura de arquetipos y diferenciación de banda) y admite sobreescritura con veredictos humanos docentes (`approved | minor_edit | pedagogical_error`).
  - Cálculo de métricas globales y desglosadas por semana y banda: `approval_rate_pct`, `pedagogical_error_rate_pct`, `avg_cost_eur`, `avg_cost_usd`, `projected_avg_cost_eur`, `avg_latency_ms`, `band_differentiation` y veredicto `passed`.
- Exportadores legibles para revisión docente:
  - `render_teacher_review_markdown(report)` → Markdown estructurado con tabla de KPIs, aviso de confidencialidad de bandas, comparativa `support / core / plus` por semana, detalle completo de cada ejercicio (enunciado, opciones/huecos/cajas, respuesta correcta, pista y feedback positivo) y checkboxes `[ ] Aprobar sin edición / [ ] Edición menor / [ ] Error pedagógico`.
  - `render_teacher_review_html(report)` → Documento HTML5 autocontenido (CSS embebido responsive e imprimible, `html.escape` en todos los textos dinámicos, tarjetas KPI con estado verde/rojo, pestañas/secciones por semana y banda, y hoja imprimible de firma del equipo docente).

### 4.2. Executable CLI (`ai_service/evals/run_homework_benchmark.py`)
- CLI ejecutable con `python evals/run_homework_benchmark.py` (desde `ai_service/`):
  - `--seed-file` (default: `../backend/app/homework/seeds/get3_curriculum.json`)
  - `--output-dir` (default: `evals/reports`)
  - `--weeks` (default: `week_a,week_b,week_c`)
  - `--bands` (default: `support,core,plus`)
  - `--pack-type` (`daily | friday_quiz`, default: `daily`)
  - `--exercise-count` (default: `7`)
  - `--teacher-review` (ruta opcional a JSON de evaluación docente)
  - `--strict-exit` (retorna código de salida `1` si `approval_rate_pct < 90.0` o `pedagogical_error_rate_pct >= 5.0`)
- Genera los artefactos `get3_calibration_report.html`, `get3_calibration_report.md` y `get3_calibration_report.json`.

### 4.3. Calibration Tuning & Frozen Regression Suite
- **Calibración en `ai_service/app/graphs/homework_generator/`**:
  - `guardrails.py`: en `ShortTextClozeExercise`, validar `len(ex.prompt) <= max_cloze_chars` para preservar pasajes Movers Part 5 sin truncarlos.
  - `mock_generator.py`: ordenar `few_shot_examples` priorizando coincidencia exacta de `difficulty_band` antes de recurrir a bandas adyacentes, y usar `max_cloze_chars` al adaptar `short_text_cloze`.
- **Tests de regresión congelados (`ai_service/tests/unit/test_homework_benchmark_regression.py`)**:
  - Ejecutan el lote completo de las 3 semanas reales de GET 3 × 3 bandas (9 packs, 63 ejercicios), verifican `approval_rate_pct >= 90.0`, `pedagogical_error_rate_pct < 5.0`, diferenciación medible entre `support`, `core` y `plus`, integridad de Movers Part 5 en Semana C (`plus`), ausencia de PII/americanismos/fugas de banda, exportación HTML/Markdown/JSON, ingesta de revisión docente (casos aprobado y rechazado) y ejecución end-to-end del CLI.

---

## 5. Security, Privacy & Compliance
- Cero PII de alumnos en el lote de calibración y en los reportes HTML/Markdown/JSON.
- Los reportes HTML/Markdown incluyen aviso explícito *"USO INTERNO DOCENTE — Las bandas Support / Core / Plus nunca son visibles para alumnos ni familias"*.
- Escapado HTML estricto (`html.escape`) en todos los campos renderizados en el reporte HTML.
- Desacoplamiento preservado: `ai_service` únicamente lee el archivo JSON curricular sin importar ningún módulo Python de `backend/`.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Generación completa de las 3 semanas reales de GET 3 × 3 bandas
- **Given**: El currículo real `get3_curriculum.json` y `homework_generator_graph` (`hw_gen_v1.0`).
- **When**: Se ejecuta `run_homework_benchmark.py` sobre Semana A (`GET3-U2 + GET3-BM1`), Semana B (`GET3-U4 + GET3-BM2`) y Semana C (`GET3-BM4`) en `support`, `core` y `plus`.
- **Then**: Se generan los 9 packs válidos sin errores, se exportan HTML, Markdown y JSON legibles para docentes, y se cumplen los objetivos `approval_rate_pct >= 90 %` y `pedagogical_error_rate_pct < 5 %`.

### Scenario 2: Diferenciación real entre bandas y fidelidad Movers Part 5 / trampas GET 3
- **Given**: Los 9 packs generados en Semana A, B y C.
- **When**: Se comparan las métricas y ejercicios entre `support`, `core` y `plus`.
- **Then**: `support` mantiene `allow_free_typing=False`, ≤ 3 opciones y cero huecos abiertos; `plus` incorpora ejercicios de mayor exigencia (p. ej. Movers Part 5 de 1–3 palabras en Semana C y `fill_blank_bank` con `allow_free_typing=True` en Semana A/C) sin confundir `mustn't` con `don't have to` ni introducir americanismos.

### Scenario 3: Ingesta de revisión docente y umbrales de aceptación
- **Given**: Un archivo JSON de veredictos humanos docentes sobre los ejercicios del lote.
- **When**: Se procesa con `evaluate_teacher_review_feedback` o `--teacher-review`.
- **Then**: Calcula con precisión la tasa de ejercicios aprobados sin edición y la tasa de errores pedagógicos, aprobando si `>= 90 %` y `< 5 %` y marcando `passed=False` (código de salida `1` con `--strict-exit`) si se incumple cualquiera de los dos umbrales.

### Scenario 4: Regresión automatizada congelada
- **Given**: `ai_service/tests/unit/test_homework_benchmark_regression.py`.
- **When**: Se ejecuta `pytest` en `ai_service`.
- **Then**: La batería completa de regresión pasa al 100 % junto a toda la suite previa sin regresiones.

---

## 7. Definition of Done Checklist
- [ ] `ai_service/app/evals/homework_benchmark.py` y CLI `ai_service/evals/run_homework_benchmark.py` implementados y tipados (`mypy --strict`).
- [ ] Ajustes de calibración en `guardrails.py` y `mock_generator.py` verificados sobre Semana A, B y C × 3 bandas.
- [ ] Reporte de calibración docente generado en HTML, Markdown y JSON bajo `ai_service/evals/reports/`.
- [ ] Batería de tests de regresión automatizados `ai_service/tests/unit/test_homework_benchmark_regression.py` pasando al 100 %.
- [ ] `pytest`, `ruff check`, `mypy --strict` y suite de regresión pasando con 0 errores y documentación actualizada (`CHANGELOG.md`, `ai_service/README.md`).
