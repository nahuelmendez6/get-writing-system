# Implementation Report: HW-QA-01 — Benchmark Pedagógico de Ejercicios con Docentes

## 1. Metadata
- **Task ID**: `HW-QA-01`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Status**: `COMPLETED`

---

## 2. Summary of Changes
Se construyó el sistema de calibración pedagógica, exportación docente y regresión automatizada para cerrar **HW FASE 2 (IA First)** sobre el currículo real de GET 3:

1. **Motor de Calibración Pedagógica (`ai_service/app/evals/homework_benchmark.py`)**:
   - Define las 3 semanas reales de calibración de GET 3 (`CALIBRATION_WEEKS`):
     - **Semana A**: `GET3-U2` + `GET3-BM1` (Shop Talk: peticiones, ofertas, números 100–1.000) + SRS reciclado.
     - **Semana B**: `GET3-U4` + `GET3-BM2` (Jobs and Duties: `have to`, `mustn't` vs `don't have to`, `Why/Because`, médico) + SRS reciclado.
     - **Semana C**: `GET3-BM4` (Story Time: verbos regulares/irregulares, conectores, Movers Part 5) + SRS reciclado.
   - Ejecuta `run_homework_generator_pipeline` en las 3 bandas (`support`, `core`, `plus`), audita cada ejercicio contra `validate_deterministic_rules` y `validate_pedagogical_guardrails`, y calcula los KPIs `approval_rate_pct` (objetivo ≥ 90 %), `pedagogical_error_rate_pct` (objetivo < 5 %), diferenciación por banda y coste medio en EUR/USD (real + proyectado en `gemini-3.5-flash`).
   - Implementa `evaluate_teacher_review_feedback` para integrar veredictos humanos docentes (`approved | minor_edit | pedagogical_error`) y recalcular los KPIs contra los umbrales de aceptación.
   - Implementa exportadores `render_teacher_review_markdown`, `render_teacher_review_html` (HTML5 imprimible autocontenido con escapado estricto `html.escape`, casillas de revisión docente y aviso de confidencialidad de bandas) y `export_calibration_reports` (HTML + Markdown + JSON).
2. **Script CLI (`ai_service/evals/run_homework_benchmark.py`)**:
   - Permite ejecutar el lote completo o subconjuntos con `--seed-file`, `--output-dir`, `--weeks`, `--bands`, `--pack-type`, `--exercise-count`, `--provider`, `--teacher-review` y `--strict-exit`.
   - Generado el lote de referencia de GET 3 en `ai_service/evals/reports/get3_calibration_report.{html,md,json}` (9 packs, 63 ejercicios, 100 % aprobable, 0 % errores pedagógicos, €0.000986/pack estimado en `gemini-3.5-flash`).
3. **Ajustes de Calibración en `homework_generator`**:
   - `ai_service/app/graphs/homework_generator/guardrails.py`: aplica `max_cloze_chars` (700 en GET 3) a `ShortTextClozeExercise.prompt` para preservar relatos completos de Cambridge A1 Movers Part 5 sin relajar el límite de 240 caracteres en los demás arquetipos.
   - `ai_service/app/graphs/homework_generator/mock_generator.py`: prioriza `few_shot_examples` coincidentes con `difficulty_band` para una diferenciación clara entre `support`, `core` y `plus`.
   - `ai_service/app/graphs/homework_generator/nodes.py`: diagnóstico explícito de tipo de excepción cuando falla una llamada HTTP a proveedor LLM.
4. **Batería de Regresión Automatizada Congelada (`ai_service/tests/unit/test_homework_benchmark_regression.py`)**:
   - Congela las pruebas de regresión sobre Semana A, B y C × 3 bandas, diferenciación `support / core / plus`, integridad Movers Part 5, revisión humana docente, seguridad XSS del HTML y ejecución CLI con `--strict-exit`.

---

## 3. Files Created & Modified
- **Created**:
  - `ai_service/app/evals/__init__.py`
  - `ai_service/app/evals/homework_benchmark.py`
  - `ai_service/evals/__init__.py`
  - `ai_service/evals/run_homework_benchmark.py`
  - `ai_service/evals/reports/get3_calibration_report.html`
  - `ai_service/evals/reports/get3_calibration_report.md`
  - `ai_service/evals/reports/get3_calibration_report.json`
  - `ai_service/tests/unit/test_homework_benchmark_regression.py`
- **Modified**:
  - `ai_service/app/graphs/homework_generator/guardrails.py`
  - `ai_service/app/graphs/homework_generator/mock_generator.py`
  - `ai_service/app/graphs/homework_generator/nodes.py`
- **Migrations Created**: None.

---

## 4. Preflight Checks
- CLI `evals/run_homework_benchmark.py --provider mock --strict-exit`: **PASS** (9 packs / 63 ejercicios, 100.0 % aprobables, 0.0 % errores pedagógicos, €0.000986/pack proyectado, 26.85 ms latencia media).
- `pytest`: **126/126 PASS** (5 nuevos tests de regresión congelados + 121 existentes, **95 %** cobertura en `homework_benchmark.py` y `run_homework_benchmark.py`).
- `ruff check`: **0 errors**.
- `mypy --strict app evals tests/unit/test_homework_benchmark_regression.py`: **0 issues** en 63 archivos.
