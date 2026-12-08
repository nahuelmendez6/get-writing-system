# Task Specification: HW-BE-05 — Motor de Repetición Espaciada (SRS) y Mini-Quiz del Viernes

## 1. Metadata
- **Task ID**: `HW-BE-05`
- **Backlog Reference**: `HW-BE-05` (FASE 4 — TAREA 4.1 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/`)
  - `HW-PRINCIPLE-1.3` (SRS determinista en PostgreSQL sin consumo de tokens IA en sesión)
  - `HW-PRINCIPLE-1.5` (Cero exposición de `learning_band` ni PII)
  - `HW-PRINCIPLE-1.6` (Resultados estructurados auditables para alumno, profesor y familias)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Implementar el motor determinista de repetición espaciada (SRS Leitner/SM-2 simplificado) por alumno y concepto curricular (`StudentConceptMastery`), conectarlo automáticamente a cada intento finalizado y a la generación de packs diarios (`SRSSelectorService`), y completar la generación y cierre estructurado del Mini-Quiz del viernes (`lo_que_dominas` ≥ 80% / `lo_que_repasar` < 80%).

---

## 3. Implementation Details

### 3.1. Database Changes & Alembic Migration `006`
1. **`StudentConceptMastery`** (`student_concept_mastery`):
   - `student_id` (FK `users.id` CASCADE, indexed)
   - `curriculum_item_id` (FK `curriculum_items.id` RESTRICT, indexed)
   - `mastery_score` (`Float`, default `50.0`, `0.0 <= mastery_score <= 100.0`)
   - `consecutive_correct` (`Integer`, default `0`, `>= 0`)
   - `total_attempts` (`Integer`, default `0`, `>= 0`)
   - `total_errors` (`Integer`, default `0`, `>= 0`)
   - `interval_days` (`Integer`, default `1`, `>= 1`)
   - `next_review_at` (`DateTime(timezone=True)`, NOT NULL, indexed)
   - `last_practiced_at` (`DateTime(timezone=True)`, nullable)
   - `UniqueConstraint("student_id", "curriculum_item_id", name="uq_student_concept_mastery_student_item")`
2. **`HomeworkPack.quiz_result_json`**: Nullable JSON/JSONB column persisting the structured Friday Mini-Quiz result (`FridayQuizResultSchema`) upon completion.
3. **Migration `006_create_student_concept_mastery_and_quiz_result.py`**: Reversible `upgrade()` and `downgrade()`.

### 3.2. Deterministic SRS Engine (`backend/app/homework/srs_service.py`)
- Leitner interval ladder: `1 → 3 → 7 → 14 → 30` days.
- Update rules per finalized exercise outcome:
  - **1st-attempt correct**: increases `mastery_score` (`+12.0`, capped at `100.0`), increments `consecutive_correct`, advances `interval_days` along `1 → 3 → 7 → 14 → 30`, sets `next_review_at = now + interval_days`.
  - **2nd-attempt correct (with hint)**: neutral `mastery_score` maintenance, sets `interval_days = 2`, `next_review_at = now + 2 days`.
  - **Final failure**: decreases `mastery_score` (`-18.0`, floored at `0.0`), resets `consecutive_correct = 0`, sets `interval_days = 1`, `next_review_at = now + 1 day` (reappearing automatically in tomorrow's pack).
- `SRSSelectorService.get_review_items(db, student_id, weekly_item_ids, limit=3, reference_time=None)`:
  - Selects due items (`next_review_at <= reference_time`) ordered by lowest `mastery_score` ASC, oldest `next_review_at` ASC.
  - Adds recall opener fallback from `recycles_item_codes` of the week's items when slots remain (ensuring at least 1 recycled recall item when no due SRS items exist).
- Wired into `HomeworkPackGenerationService` (`generate_initial_weekly_packs` and `ensure_day_pack_for_student`) so a Tuesday error automatically causes that item to be included in Wednesday's pack.

### 3.3. Friday Mini-Quiz Service (`backend/app/homework/friday_quiz_service.py`)
- Balanced generation covering all `weekly_items` of the `WeeklyClassLog` (`pack_type = friday_quiz`, `day_index = 5`, 8–10 exercises, 1 attempt without hint).
- Structured closure calculation (`compute_friday_quiz_result`):
  - Computes total Friday Mini-Quiz score (`total_score_pct`, `correct_count`, `total_count`).
  - Aggregates weekly + quiz attempt accuracy per `CurriculumItem`:
    - `lo_que_dominas`: items with accuracy `>= 80%`.
    - `lo_que_repasar`: items with accuracy `< 80%`.
  - Persists result into `HomeworkPack.quiz_result_json` and returns it in `HomeworkAnswerResultResponse.friday_quiz_result` and `StudentHomeworkPackPublicSchema.friday_quiz_result`.
