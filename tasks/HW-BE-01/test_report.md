# Test Report: HW-BE-01 — Modelado Curricular, Bandas Privadas y Registro Semanal

## 1. Metadata
- **Task ID**: `HW-BE-01`
- **Tester**: Tester Agent
- **Date**: `2026-12-03`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

## 2. Execution Summary
| Check | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| Full Backend Test Suite | `.venv/bin/pytest -v` | **PASS** | 37/37 passed (7 new HW-BE-01 + 30 existing, 0 regressions) |
| Module Coverage | `COVERAGE_CORE=ctrace .venv/bin/pytest --cov=app/homework` | **PASS** | **100%** (245/245 statements in `app/homework/`) |
| Linter | `.venv/bin/ruff check .` | **PASS** | 0 errors |
| Static Type Check | `.venv/bin/mypy app tests` & migration `003` | **PASS** | 0 issues across 49 files (`strict = true`) |
| Alembic Graph | `.venv/bin/alembic heads` & `history` | **PASS** | Single head `003`, linear chain `001 -> 002 -> 003` |

## 3. Verified Scenarios
- Multi-level `CurriculumProfile` (`GET_3`, `GET_1`), units (`book`, `bridging`, `phonics`), and items (`vocabulary`, `grammar`, `phonics`) with JSONB structures and `(term, sort_order)` ordering.
- `Course` with linked `curriculum_profile_id` and Writing `Course` with `curriculum_profile_id=None`.
- `CourseEnrollment.learning_band` default `core`, explicit `plus`, and strict schema isolation (`CourseEnrollmentPublicSchema` never exposes `learning_band`).
- `WeeklyClassLog` + `WeeklyLogItem` uniqueness (`(course_id, week_start_date)` and `(weekly_log_id, curriculum_item_id)`) and clean session rollback recovery.
- Database `CheckConstraint` validation for invalid age ranges and terms.
- Reversible migration `003` `upgrade()` and `downgrade()` preserving existing Writing tables (`rubrics`).
- `/api/v1/homework/health` integration route and OpenAPI non-regression across `/api/v1/rubrics` and `/api/v1/consumption/*`.

## 4. Security & Privacy Verification
- Zero leakage of `learning_band` in `CourseEnrollmentPublicSchema`.
- Zero `ai_service` / LangGraph imports in `backend/app/homework/`.
- Zero secrets or hardcoded credentials.
