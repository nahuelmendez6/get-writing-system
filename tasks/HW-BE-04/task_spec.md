# Task Specification: HW-BE-04 — Evaluador Determinista de Respuestas y Gamificación por Constancia

## 1. Metadata
- **Task ID**: `HW-BE-04`
- **Backlog Reference**: `HW-BE-04` (FASE 3 — TAREA 3.2 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/`)
  - `HW-PRINCIPLE-1.3` (Evaluación determinista en backend Python puro, 0 llamadas LLM, < 100 ms)
  - `HW-PRINCIPLE-1.4` (Soporte cerrado para los 7 arquetipos interactivos)
  - `HW-PRINCIPLE-1.5` (Cero exposición de `learning_band` ni PII)
  - `HW-PRINCIPLE-1.6` (Persistencia auditable de cada `HomeworkAttempt` para Vista Espejo)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir el motor determinista de evaluación de los 7 arquetipos interactivos (`ExerciseGraderService`), la persistencia de intentos (`HomeworkAttempt`) y el motor de gamificación por constancia (`StudentGamificationStats` y `GamificationService`), exponiendo `POST /api/v1/homework/session/{token}/answer` y `POST /api/v1/homework/my-session/answer`.

---

## 3. Implementation Details

### 3.1. Database Models & Alembic Migration `005`
1. **`HomeworkAttempt`** (`homework_attempts`):
   - `pack_id` (FK `homework_packs.id` CASCADE, indexed)
   - `exercise_id` (`String(64)`, NOT NULL)
   - `curriculum_item_id` (FK `curriculum_items.id` RESTRICT, nullable, indexed)
   - `student_answer_json` (`JSON/JSONB`, NOT NULL)
   - `is_correct` (`Boolean`, NOT NULL)
   - `attempt_number` (`Integer`, CheckConstraint `attempt_number IN (1, 2)`)
   - `response_time_ms` (`Integer`, CheckConstraint `response_time_ms >= 0`)
   - `created_at`, `updated_at`
   - `UniqueConstraint("pack_id", "exercise_id", "attempt_number", name="uq_homework_attempts_pack_exercise_attempt")`
2. **`StudentGamificationStats`** (`student_gamification_stats`):
   - `student_id` (PK + FK `users.id` CASCADE)
   - `current_streak` (`Integer`, default `0`, `>= 0`)
   - `longest_streak` (`Integer`, default `0`, `>= 0`)
   - `total_stars` (`Integer`, default `0`, `>= 0`)
   - `badges_json` (`JSON/JSONB`, default `[]`)
   - `last_practice_date` (`Date`, nullable)
   - `created_at`, `updated_at`
3. **Migration `005_create_homework_attempts_and_gamification.py`**: reversible `upgrade()` / `downgrade()`.

### 3.2. Deterministic Grader (`backend/app/homework/grader.py`)
- Pure Python, 0 LLM calls, `< 100 ms` across all 7 archetypes:
  - Normalization: lowercase, whitespace collapse, edge punctuation stripping, curly apostrophe normalization, bidirectional British English contraction equivalence (`don't` ↔ `do not`, `mustn't` ↔ `must not`, `it's got` ↔ `it has got`, `I've got` ↔ `I have got`, `I'd like` ↔ `I would like`, etc.).
  - Item-by-item evaluation for `bucket_sort`.
  - Gap-by-gap evaluation for `short_text_cloze` enforcing `1..max_words` (1–3 words) on open Movers Part 5 gaps.
  - 2-attempt rule on `daily`/`phonics` packs (Attempt 1 fail → `allow_retry=True` + `hint`, NO `correct_answer`; Attempt 2 fail → `allow_retry=False` + `correct_answer` + encouragement).
  - 1-attempt rule on `friday_quiz` (no hint, immediate finalization).

### 3.3. Effort-Centered Gamification (`backend/app/homework/gamification.py`)
- Stars awarded for exercise completion, persistence after error, and finishing packs (never penalizing with lost lives).
- Weekday-aware streak calculation (configurable school days Mon–Fri so weekends never break a streak).
- Badges unlocked: `"Primer paso"`, `"3 días seguidos"`, `"Semana completa"`, `"Sin rendirse"`, `"Campeón del viernes"`.
- Wired into `HomeworkSessionService` so `GET /session/{token}` and `GET /my-session` expose live persisted stats.

### 3.4. Answer Submission Endpoints
- `POST /api/v1/homework/session/{token}/answer`
- `POST /api/v1/homework/my-session/answer` (JWT `STUDENT`)
