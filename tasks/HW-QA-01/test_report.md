# Test Report: HW-QA-01 — Benchmark Pedagógico de Ejercicios con Docentes

## 1. Metadata
- **Task ID**: `HW-QA-01`
- **Tester**: Tester Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

---

## 2. Execution Summary
| Subsystem | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| GET 3 Calibration CLI | `python evals/run_homework_benchmark.py --provider mock --strict-exit` | **PASS** | 9 packs / 63 ejercicios (Semana A, B, C × `support/core/plus`); **100.0 %** aprobables (≥ 90 %), **0.0 %** errores pedagógicos (< 5 %), €0.000986/pack proyectado (`gemini-3.5-flash`), 26.85 ms latencia media |
| `ai_service` Tests & Coverage | `pytest -q --cov=app.evals.homework_benchmark --cov=evals.run_homework_benchmark` | **PASS** | **126/126** passed (5 nuevos tests de regresión congelados + 121 existentes, 0 regresiones); **95 %** cobertura (`homework_benchmark.py` 95 %, `run_homework_benchmark.py` 92 %) |
| `ai_service` Lint | `ruff check` | **PASS** | 0 errors |
| `ai_service` Typecheck | `mypy --strict app evals tests/unit/test_homework_benchmark_regression.py` | **PASS** | 0 issues en 63 archivos |

---

## 3. Verified Acceptance Scenarios
1. **3 Real GET 3 Weeks × 3 Bands Batch**: Verified Semana A (`GET3-U2 + GET3-BM1`), Semana B (`GET3-U4 + GET3-BM2`), and Semana C (`GET3-BM4`) in `support`, `core`, and `plus` generate 9 valid packs (63 exercises) with 0 deterministic or pedagogical guardrail errors and export readable HTML, Markdown, and JSON reports.
2. **Band Differentiation & Movers Part 5 Integrity**: Verified `support` has 0 free typing and 0 open cloze gaps, `core` keeps bank-assisted scaffolding, `plus` introduces controlled free typing and intact untruncated Cambridge A1 Movers Part 5 stories (1–3 word open answers), and `support` vs `plus` packs are distinct in every week.
3. **Human Teacher Review Integration & KPI Gates**: Verified `evaluate_teacher_review_feedback` and `--teacher-review --strict-exit` accurately compute approval and pedagogical error rates, returning exit code `0` when passing (≥ 90 % / < 5 %) and exit code `1` when thresholds are breached.
4. **HTML/Markdown/JSON Exports & XSS Safety**: Verified teacher confidentiality banner (`USO INTERNO DOCENTE`), printable HTML structure, strict HTML escaping (`<script>` never emitted unescaped), Markdown teacher checklists, and clean JSON round-trip validation.

---

## 4. Security & Privacy Verification
- Zero student PII in calibration datasets, generated packs, or exported teacher reports.
- Strict `html.escape` applied to all dynamic text rendered in HTML reports.
- Zero Python imports from `backend/` (pure JSON seed file loading).
