# Task Specification: HW-BE-03 — Persistencia de Packs, Worker Celery y Enlaces Semanales

## 1. Metadata
- **Task ID**: `HW-BE-03`
- **Backlog Reference**: `HW-BE-03` (FASE 3 — TAREA 3.1 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/` + infraestructura Celery reutilizable en `backend/app/core/celery_app.py`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/`)
  - `HW-PRINCIPLE-1.2` (Desacoplamiento total de `ai_service` vía HTTP interno con contratos Pydantic)
  - `HW-PRINCIPLE-1.3` (Generación IA asíncrona vía Celery/Redis; cero tokens IA durante la sesión del alumno salvo fallback controlado)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores — solo los 7 arquetipos cerrados)
  - `HW-PRINCIPLE-1.5` (Privacidad estricta de `learning_band` y cero PII en tokens, prompts y logs)
  - `HW-PRINCIPLE-1.6` (Persistencia auditable de packs generados para Vista Espejo docente)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Completar la infraestructura de persistencia de packs de deberes, generación asíncrona vía Celery + `ai_service`, enlaces semanales seguros por token y los endpoints de sesión del alumno (`GET /api/v1/homework/session/{token}` y `GET /api/v1/homework/my-session`), garantizando idempotencia estricta, reutilización por banda para ahorro de costes IA y saneamiento completo de respuestas correctas y `learning_band` en cualquier respuesta enviada al navegador.

---

## 3. Implementation Details

### 3.1. Database Models & Alembic Migration `004`
1. **`HomeworkPack`** (`homework_packs`):
   - `student_id` (`UUID`, FK `users.id` CASCADE, indexed)
   - `weekly_log_id` (`UUID`, FK `weekly_class_logs.id` CASCADE, indexed)
   - `pack_type` (`daily | friday_quiz | phonics`)
   - `day_index` (`int`, 1..5)
   - `target_date` (`Date`, indexed)
   - `band_snapshot` (`support | core | plus`, NOT NULL)
   - `pack_title` (`String(200)`, default `""`)
   - `estimated_minutes` (`int`, default `10`)
   - `exercises_json` (`JSON/JSONB`, default `[]`)
   - `prompt_version` (`String(50)`, nullable)
   - `model_used` (`String(100)`, nullable)
   - `token_usage_json` (`JSON/JSONB`, nullable)
   - `error_message` (`Text`, nullable)
   - `status` (`pending | ready | in_progress | completed | failed`, default `pending`)
   - `completed_at` (`DateTime(timezone=True)`, nullable)
   - `UniqueConstraint("weekly_log_id", "student_id", "day_index", name="uq_homework_packs_log_student_day")`
2. **`WeeklyAccessToken`** (`weekly_access_tokens`):
   - `student_id` (`UUID`, FK `users.id` CASCADE, indexed)
   - `weekly_log_id` (`UUID`, FK `weekly_class_logs.id` CASCADE, indexed)
   - `token_hash` (`String(64)`, unique, indexed — SHA-256 hex digest)
   - `expires_at` (`DateTime(timezone=True)`, NOT NULL — 7–10 días)
   - `revoked_at` (`DateTime(timezone=True)`, nullable)
   - `last_used_at` (`DateTime(timezone=True)`, nullable)
   - `UniqueConstraint("weekly_log_id", "student_id", name="uq_weekly_access_tokens_log_student")`
3. **Migration `004_create_homework_packs_and_access_tokens.py`**: Reversible `upgrade()` and `downgrade()`.

### 3.2. Internal HTTP Client (`backend/app/homework/ai_client.py`)
- Calls `POST {AI_SERVICE_URL}/internal/homework/generate` via `httpx.AsyncClient` with explicit timeout and `X-Internal-API-Key` header.
- Strict Pydantic request (`HomeworkGenerationRequest`) and response (`HomeworkPackOutput`) validation.
- Raises `HomeworkAIServiceError` on network/timeout/HTTP/validation failures without leaking PII or API keys.

### 3.3. Celery Worker & Idempotent Generation (`backend/app/core/celery_app.py`, `backend/app/homework/tasks.py`, `backend/app/homework/pack_service.py`)
- Celery task `generate_initial_weekly_packs(weekly_log_id)` wired into `on_weekly_log_published`.
- Creates idempotent `WeeklyAccessToken` (SHA-256 hash of `secrets.token_urlsafe(32)`, zero PII) for every `ACTIVE` enrolled student.
- Generates Day 1 `HomeworkPack` per active student with band-level caching (reusing one `ai_service` call per `(band, srs_signature)` when no student-specific SRS items differentiate them, saving ~60% AI cost) and strict idempotency on `(weekly_log_id, student_id, day_index)`.
- Records BE-14 `TokenUsageRecord` via `ConsumptionManager` whenever a fresh AI call succeeds.
- Controlled fallback: when a student opens a session for a day (`day_index` 1–5) whose pack does not yet exist or is `pending`/`failed`, triggers on-demand generation (or returns clean `pending` state without breaking the session if generation is enqueued/unavailable).

### 3.4. Student-Safe Serializer & Session Endpoints
- `StudentExercisePublicSchema` (discriminated union across all 7 archetypes) strictly strips:
  - `difficulty_band` (private `learning_band` NEVER exposed)
  - `correct_option_index` (`multiple_choice`, `dialogue_response`, `phonics_sound_match`)
  - `accepted_answers` (`fill_blank_bank`, `short_text_cloze` gaps)
  - `accepted_sentences` (`word_unscramble`)
  - `correct_bucket` (`bucket_sort` items)
  - `hint` (not leaked up front; delivered upon 1st wrong attempt in `HW-BE-04`)
- Endpoints:
  - `GET /api/v1/homework/session/{token}` (token-based access for primary students; updates `last_used_at`; returns `401` on invalid/expired/revoked token)
  - `GET /api/v1/homework/my-session` (JWT Bearer authenticated for `STUDENT` role; `403` for non-students)
- Response (`StudentHomeworkSessionResponse`):
  - `student_first_name` (only first name, no surname/email)
  - `course_name`, `level_code`, `age_min`, `age_max`, `session_minutes_target`
  - `week_start_date`, `active_day_index`
  - `weekly_progress` (Monday–Friday `day_index` 1..5 status summary)
  - `gamification` (`current_streak`, `longest_streak`, `total_stars`, `badges` — baseline zeros until `HW-BE-04` populates `StudentGamificationStats`)
  - `active_pack` (`StudentHomeworkPackPublicSchema` with sanitized `StudentExercisePublicSchema` list, or `None` if unavailable)
