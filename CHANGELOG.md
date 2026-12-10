# Changelog — Get Idiomas AI Writing System

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added - 2026-12-10 (HW-AI-04 — Automatización Dual de Carga Curricular CLI + Web · Fase 6)
- **AI Document Extractor & `curriculum_ingestor_graph` (`ai_service/app/core/document_extractor.py`, `app/schemas/curriculum_ingest.py`, `app/graphs/curriculum_ingestor/`, `POST /internal/homework/curriculum/ingest`)**:
  - Added lightweight `.pdf` (`pypdf`), `.docx` (`python-docx`, headings/paragraphs/Markdown tables), and `.txt`/`.md` extraction with defensive limits (15 MB/file, 10 files / 40 MB total), automatic scanned-page detection (`< 30` chars reported in `suspected_scanned_pages` & `warnings`), and pre-LLM PII redaction under strict ZDR policy.
  - Built 4-node LangGraph `curriculum_ingestor_graph` (`extract_and_sanitize` → `chunk_and_index` → `structure_curriculum` → `validate_seed_schema`, `PROMPT_VERSION = "curr_ingest_v1.0"`, dedicated `INGEST_LLM_MODEL_NAME`, bounded retries, British English & existing-code preservation guardrails, offline `mock_generator`).
  - Synchronized `ai_service/openapi.json` (14 paths) and added 7 unit tests in `ai_service/tests/unit/test_curriculum_ingestor.py` (`138/138` `ai_service` tests passing).
- **Async Backend Ingestion Jobs, ADMIN API & Technical CLI (`backend/alembic/versions/008_create_curriculum_ingestion_jobs.py`, `app/homework/models.py`, `ingestion_schemas.py`, `ingestion_service.py`, `ai_client.py`, `tasks.py`, `routers.py`, `seeds/ingest_cli.py`)**:
  - Added `CurriculumIngestionJob` model and reversible Alembic migration `008` plus Celery task `process_curriculum_ingestion_job_task` with guaranteed temporary-file cleanup in `finally` and `BE-14` token/cost tracking (`operation_type="curriculum_ingestion"`).
  - Exposed 7 strictly `ADMIN`-only REST endpoints (`/curriculum/ingest` POST/GET, `/curriculum/ingest/{job_id}` GET/PATCH, `/curriculum/ingest/{job_id}/publish`, `/curriculum/import-json`, `/curriculum/profiles/{profile_id}/export-json`) with live DB diff preview and idempotent `load_curriculum_seed()` publishing.
  - Added Path 1 CLI (`backend/app/homework/seeds/ingest_cli.py`) supporting `--source-dir`, `--file`, `--out`, `--load`, `--merge-existing`, `--export-profile`, and `--mock`.
  - Synchronized `backend/openapi.json` (47 paths) and added integration tests in `backend/tests/integration/test_curriculum_ingestion_api.py` (`103/103` `backend` tests passing, 0 `ruff`/`mypy --strict` errors).
- **Admin Web UI (`/curriculum`) & User Documentation (`frontend/src/features/curriculum/`, `docs/MANUAL_DE_USUARIO.md`, `docs/guias/`, `docs/backlog/curriculum-ingestion-plan.md`, `tasks/HW-AI-04/`)**:
  - Built `ADMIN`-only `/curriculum` (`Currículos y Booklets`) with `CurriculumManagementPage`, multi-file drag-and-drop `CurriculumUploadModal`, live polling `IngestionProgressBanner`, visual + advanced JSON `CurriculumDraftEditor` (existing `En BD` code locks + pre-publish diff modal), and `CurriculumJsonImportModal` (`dry_run`).
  - Expanded frontend test suite to `21/21` passing tests (`npm test`) and verified clean `tsc -b && vite build`.
  - Authored complete user manual (`docs/MANUAL_DE_USUARIO.md`), 4 role-specific quick guides (`docs/guias/GUIA_{DIRECCION,DOCENTES,ALUMNOS,FAMILIAS}.md`), and `tasks/HW-AI-04/` spec & reports.

### Added - 2026-12-08 (HW-DEMO-01 — Login Real JWT, Backoffice y Demo Readiness · Fase 4.5)
- **Real JWT Auth & Backoffice APIs (`backend/app/api/v1/endpoints/{auth,users,courses}.py`, `app/core/{security,seed_demo}.py`)**:
  - Implemented `hashlib.scrypt` password hashing (initial password = DNI), JWT `/api/v1/auth/{login,me,change-password}`, `ADMIN`-only `/api/v1/users` & `/api/v1/courses` management, real `POST /api/v1/homework/courses/{course_id}/students/{student_id}/weekly-link` token issuance, and idempotent `seed_demo.py`.
- **Prototype Removal & Real Productive Navigation (`frontend/src/`)**:
  - Removed `DevRoleSwitcher.tsx`, 1-click demo logins, role switchers, and `DevPreview*` runtime fallbacks; connected login, users, courses, and homework screens exclusively to live backend APIs.

### Added - 2026-12-08 (HW-FE-03 — Agente 3: Deberes Inteligentes · Fase 4 Completa)
- **Teacher Weekly Monitoring Dashboard & Mirror View (`frontend/src/features/homework/pages/HomeworkCourseDashboardPage.tsx`, `components/monitoring/StudentMirrorDrawer.tsx`, `components/monitoring/FamilySummariesTab.tsx`)**:
  - Built role-guarded `/homework/dashboard` (`ADMIN` and `TEACHER` only; accessible from `Sidebar.tsx` `"Seguimiento Deberes"` and quick link `"Seguimiento y Familias"` in `WeeklyLogChecklistPage.tsx`).
  - Added top Active Alerts banner (`inactive_student`, `high_error_student`, `high_error_group`) with one-click `"Marcar como vista"` (`PATCH /alerts/{id}/resolve`).
  - Built Student × L–J weekly practice matrix with private `learning_band` badge, Friday Mini-Quiz score, streak, `"Copiar enlace semanal"` action, and `"Vista Espejo"` drawer displaying exact packs, exercises, Attempt 1 & Attempt 2 answers, hints shown, and Rojo/Ámbar/Verde SRS concept mastery table.
  - Built `"Resúmenes para familias"` tab allowing teachers to review, edit (preserving immutable original AI `summary_json`), `"Guardar y aprobar"`, `"Enviar por email"`, `"Copiar texto para WhatsApp"`, and see `"Abierto por la familia"` badge (`opened_at` / `open_count`).
- **Public Mobile-First Family Report (`frontend/src/features/homework/pages/FamilyReportPage.tsx`, `routes/AppRoutes.tsx`)**:
  - Mounted unauthenticated public route `/family-report/:token` with Get Idiomas branding, days practiced, current streak, Friday Mini-Quiz score, and 4 warm Spanish blocks optimized for `< 5s` mobile reading.
  - Strictly exposes first name only (`student_first_name`), zero surnames/emails, and zero `learning_band`.
- **Typed Monitoring API, DEV Preview & Automated Suite (`types/monitoring.ts`, `api/monitoringApi.ts`, `tests/homework.test.tsx`)**:
  - Synchronized strict TypeScript contracts (0 `any`) 1:1 with `HW-BE-06` (`HttpHomeworkMonitoringApiClient` covering all 8 endpoints + DEV-only `DevPreviewHomeworkMonitoringApiClient` disabled in `PROD`).
  - Expanded frontend test suite to 19/19 passing tests (`npm test`) and verified clean `tsc -b && vite build`.

### Added - 2026-12-08 (HW-BE-06 — Agente 3: Deberes Inteligentes · Fase 4)
- **Teacher Alerts & Weekly Family Summaries Persistence (`backend/app/homework/models.py`, `backend/app/models/academic.py`, Alembic `007`)**:
  - Added `Course.auto_send_family_summary` (`Boolean`, default `False` during pilot for teacher review).
  - Implemented `TeacherAlert` (`inactive_student | high_error_student | high_error_group`, `warning | high`, `payload_json`, `resolved_at`, `resolved_by`) and `WeeklyFamilySummary` (immutable `summary_json`, optional `teacher_edited_json`, unique SHA-256 `share_token_hash`, `draft | approved | sent`, `sent_at`, `opened_at`, `open_count`, unique `(weekly_log_id, student_id)`).
  - Added reversible Alembic migration `007_create_teacher_alerts_and_family_summaries.py`.
- **Celery Beat Weekly Automation (`backend/app/core/celery_app.py`, `automation_service.py`, `tasks.py`, `docker-compose.yml`)**:
  - Configured Celery Beat (`Europe/Madrid`) and `celery_beat` container with 4 idempotent jobs: `03:00` Tue–Fri nightly SRS pack pre-generation (`friday_quiz` on Fridays), Wed `20:00` / Sat `10:00` alert detection (`inactive_student`, `high_error_student` >60% with >=3 attempts, `high_error_group` >40% class), and Sun `11:00` Spanish family summary generation (`BE-14` logged).
- **Teacher Dashboard, Mirror View, Alerts & Family Delivery APIs (`backend/app/homework/dashboard_service.py`, `monitoring_schemas.py`, `email_delivery.py`, `routers.py`)**:
  - Exposed 8 REST endpoints: `GET /courses/{course_id}/dashboard`, `GET /courses/{course_id}/students/{student_id}/mirror`, `GET /alerts`, `PATCH /alerts/{alert_id}/resolve`, `GET /family-summaries`, `PATCH /family-summaries/{summary_id}`, `POST /family-summaries/{summary_id}/send` (SMTP + `/family-report/{token}` URL + WhatsApp text), and public zero-PII `GET /family-report/{share_token}` (increments `open_count` & sets `opened_at`, never leaks `learning_band` or surname).
  - Synchronized `backend/openapi.json` (31 paths), `.env.example`, and added integration tests in `backend/tests/integration/test_homework_automation_and_dashboard.py`.

### Added - 2026-12-08 (HW-AI-03 — Agente 3: Deberes Inteligentes · Fase 4)
- **Anonymized Weekly Family Summary Contracts (`ai_service/app/schemas/homework.py`, decoupled mirror in `backend/app/homework/exercise_schemas.py`)**:
  - Defined `FamilySummaryRequest` (`student_first_name` only — rejecting emails/surnames, `level_name`, `week_label`, `days_practiced`, `total_minutes`, `current_streak`, `topics_covered`, nullable `friday_quiz_score`, `mastered_topics`, `review_topics`, `common_traps_hit`, `language: "es"`).
  - Defined `FamilySummaryOutput` with 4 structured Spanish blocks (`what_we_worked_on`, `effort_and_consistency`, `strengths_and_next_steps`, `home_tip_2min`) plus `model_used`, `prompt_version` (`fam_sum_v1.0`), and `BE-14` `token_usage`.
- **LangGraph `family_summary_graph` & Internal Endpoint (`ai_service/app/graphs/family_summary/`, `app/api/v1/endpoints/homework.py`)**:
  - Built 3-node compiled `StateGraph` (`prepare_family_context` → `generate_family_summary` → `validate_family_summary`) with ZDR enforcement (`ZDRClientManager`, `enforce_zdr_policy`), bounded retry loop (`MAX_RETRIES = 2`, HTTP `502` on exhaustion), and Spanish guardrails enforcing mobile reading cap (`<= 180` words / `< 40s`), warm guilt-free tone (0–1 days and 5/5 perfect), zero `learning_band` leakage, zero hard PII, and strict factual fidelity (never fabricates quiz scores when `None`).
  - Exposed `POST /internal/homework/family-summary` protected by `verify_internal_api_key`, synchronized `ai_service/openapi.json` (12 paths) and `ai_service/README.md`, and added unit + API tests in `ai_service/tests/unit/test_family_summary_graph.py` (131/131 `ai_service` tests passing, 0 `ruff`/`mypy --strict` errors).

### Added - 2026-12-08 (HW-BE-05 — Agente 3: Deberes Inteligentes · Fase 4)
- **Spaced-Repetition Mastery Model & Migration (`backend/app/homework/models.py`, Alembic `006`)**:
  - Implemented `StudentConceptMastery` (`student_id`, `curriculum_item_id`, `mastery_score` 0–100, `consecutive_correct`, `total_attempts`, `total_errors`, `interval_days`, `next_review_at`, `last_practiced_at`) with unique constraint `uq_student_concept_mastery_student_item` and due-item composite index.
  - Added nullable `HomeworkPack.quiz_result_json` in reversible Alembic migration `006_create_student_concept_mastery_and_quiz_result.py`.
- **Deterministic Leitner / SM-2 Engine & Selector (`backend/app/homework/srs_service.py`)**:
  - Built `SRSService` updating `StudentConceptMastery` automatically on every finalized exercise outcome: 1st-attempt win advances `interval_days` along `1 → 3 → 7 → 14 → 30` and increases `mastery_score`; 2nd-attempt win (with hint) maintains mastery neutrally with `interval_days = 2`; final failure drops mastery, resets `consecutive_correct = 0`, and sets `interval_days = 1` so the concept reappears the next day.
  - Built `SRSSelectorService.get_review_items(student_id, weekly_item_ids, limit=3)` selecting due items (`next_review_at <= reference_time`) ordered by lowest `mastery_score` first with `recycles_item_codes` recall-opener fallback, wired directly into `HomeworkPackGenerationService`.
- **Friday Mini-Quiz Structured Outcome (`backend/app/homework/friday_quiz_service.py`, `answer_service.py`, `student_schemas.py`)**:
  - Built `FridayQuizService.compute_and_persist_result` calculating total Friday quiz score and classifying week/quiz items into `lo_que_dominas` (`>= 80%`) and `lo_que_repasar` (`< 80%`), persisted in `HomeworkPack.quiz_result_json` and exposed via `friday_quiz_result` on answer and session responses.
  - Synchronized `backend/openapi.json` and added unit + integration tests in `backend/tests/unit/test_homework_srs_and_friday_quiz.py`.

### Added - 2026-12-08 (HW-FE-02 — Agente 3: Deberes Inteligentes · Fase 3 MVP Vertical Completa)
- **Student Homework Player & Routes (`frontend/src/features/homework/pages/HomeworkPlayerPage.tsx`, `routes/AppRoutes.tsx`, `Sidebar.tsx`)**:
  - Mounted public weekly-link route `/hw/:token` (direct mobile/tablet access for primary students without login redirect) and JWT-authenticated `/student/homework` route (`STUDENT` role, with `"Mis Deberes"` nav item in `Sidebar.tsx` keeping teacher-only `/homework` strictly isolated).
  - Implemented age-adaptive visual theming (`resolvePlayerTheme(age_min, age_max)`): playful high-touch Primary UI for GET 1–4 (`<= 11` years) and sober Cambridge academic Teen UI (`>= 12` years).
  - Built weekly welcome screen (Mon–Fri progress bar, streak, stars, `"Empezar mis 10 minutos de hoy"`), exercise progress bar, gentle Attempt-1 hint callout, star/badge celebrations, healthy daily mission completion screen (`"¡Misión de hoy completada! Vuelve mañana para otros 10 minutos"`), and full `Loading` / `Pending` / `Error` states.
- **Closed-Archetype Interactive Cards — Zero Free Chat (`frontend/src/features/homework/components/player/`)**:
  - Built `MultipleChoiceCard.tsx`, `DialogueResponseCard.tsx`, `FillBlankBankCard.tsx`, `WordUnscrambleCard.tsx` (tap-to-order without difficult mobile drag-and-drop), `BucketSortCard.tsx` (Caja A / Caja B item-by-item feedback), `ShortTextClozeCard.tsx` (Movers Part 4 chips & Part 5 1–3 word counter), and `PhonicsSoundMatchCard.tsx`.
- **Typed Student API & DEV Preview Client (`types/studentSession.ts`, `api/studentHomeworkApi.ts`)**:
  - Synchronized strict TypeScript contracts (0 `any`, zero `learning_band`) with `HW-BE-03` & `HW-BE-04`, added `HttpStudentHomeworkApiClient`, and added DEV-only `DevPreviewStudentHomeworkApiClient` (`/hw/demo`, `/hw/teen-demo`, `/student/homework`) disabled in production builds.
  - Expanded frontend automated suite to 16/16 passing tests (`npm test`) and verified clean `tsc -b && vite build`.

### Added - 2026-12-08 (HW-BE-04 — Agente 3: Deberes Inteligentes)
- **Auditable Attempts & Student Gamification Persistence (`backend/app/homework/models.py`, Alembic `005`)**:
  - Implemented `HomeworkAttempt` (`pack_id`, `exercise_id`, `curriculum_item_id`, `student_answer_json`, `is_correct`, `attempt_number` 1–2, `response_time_ms`) with unique idempotency constraint `uq_homework_attempts_pack_exercise_attempt`.
  - Implemented `StudentGamificationStats` (`student_id` PK/FK, `current_streak`, `longest_streak`, `total_stars`, `badges_json`, `last_practice_date`) and reversible Alembic migration `005_create_homework_attempts_and_gamification.py`.
- **Pure-Python Deterministic Grader (`backend/app/homework/grader.py`)**:
  - Built `ExerciseGraderService` evaluating all 7 closed interactive archetypes in pure Python (0 LLM calls, `< 100 ms`), with British English text normalization (case, whitespace, punctuation, curly apostrophes, bidirectional contractions such as `don't` ↔ `do not`, `mustn't` ↔ `must not`, `it's got` ↔ `it has got`, `I've got` ↔ `I have got`, `I'd like` ↔ `I would like`).
  - Added item-by-item `bucket_sort` evaluation, gap-by-gap `short_text_cloze` evaluation enforcing Cambridge A1 Movers Part 5 1–3 word limits, 2-attempt rule with hint on `daily`/`phonics` packs (never leaking answers on Attempt 1), and 1-attempt no-hint rule on `friday_quiz`.
- **Effort-Centered Gamification & Answer Endpoints (`backend/app/homework/gamification.py`, `answer_service.py`, `session_service.py`, `routers.py`)**:
  - Built `GamificationService` awarding effort/completion stars without life penalties, weekday-aware streaks surviving weekends (`HOMEWORK_SCHOOL_WEEKDAYS`), and consistency badges (`Primer paso`, `3 días seguidos`, `Semana completa`, `Sin rendirse`, `Campeón del viernes`).
  - Exposed `POST /api/v1/homework/session/{token}/answer` and `POST /api/v1/homework/my-session/answer`, wired live persisted stats into `GET /session/{token}` and `GET /my-session`, synchronized `backend/openapi.json` (23 paths), and added 13 unit/integration tests.

### Added - 2026-12-08 (HW-BE-03 — Agente 3: Deberes Inteligentes)
- **Homework Pack & Weekly Access Token Persistence (`backend/app/homework/models.py`, Alembic `004`)**:
  - Implemented `HomeworkPack` (`student_id`, `weekly_log_id`, `pack_type: daily | friday_quiz | phonics`, `day_index` 1–5, `target_date`, `band_snapshot`, `pack_title`, `estimated_minutes`, `exercises_json`, `prompt_version`, `model_used`, `token_usage_json`, `status: pending | ready | in_progress | completed | failed`, `completed_at`) with idempotency constraint `uq_homework_packs_log_student_day`.
  - Implemented `WeeklyAccessToken` (`student_id`, `weekly_log_id`, unique SHA-256 `token_hash`, `expires_at` 7–10 days, `revoked_at`, `last_used_at`) with zero-PII URL-safe token generation (`secrets.token_urlsafe(32)`) and idempotency constraint `uq_weekly_access_tokens_log_student`.
  - Added reversible Alembic migration `004_create_homework_packs_and_access_tokens.py` (`upgrade head` / `downgrade -1`).
- **Decoupled AI Client, Celery Worker & Band-Shared Generation (`backend/app/homework/ai_client.py`, `backend/app/core/celery_app.py`, `backend/app/homework/pack_service.py`, `backend/app/homework/tasks.py`)**:
  - Built strictly decoupled `HomeworkAIServiceClient` calling `POST /internal/homework/generate` over internal HTTP with `X-Internal-API-Key`, timeouts, and strict `HomeworkGenerationRequest` → `HomeworkPackOutput` Pydantic validation.
  - Added reusable Celery + Redis app (`backend/app/core/celery_app.py`), `celery_worker` service in `docker-compose.yml`, and tasks `homework.generate_initial_weekly_packs` (wired into `on_weekly_log_published`) and `homework.generate_student_day_pack`.
  - Implemented idempotent Day-1 pack batch generation with per-band AI reuse (`(learning_band, srs_signature)` cache saving ~60% AI calls), `BE-14` token usage persistence via `ConsumptionManager`, and controlled on-demand/async fallback for non-pregenerated days.
- **Student-Safe Serializer & Session Endpoints (`backend/app/homework/student_schemas.py`, `session_service.py`, `routers.py`)**:
  - Created `StudentExercisePublicSchema` (`extra="forbid"`) structurally stripping all solutions (`correct_option_index`, `accepted_answers`, `accepted_sentences`, `correct_bucket`, gap solutions), `hint`, `positive_feedback`, and private `difficulty_band` / `learning_band`.
  - Exposed `GET /api/v1/homework/session/{token}` (token-validated primary student access updating `last_used_at`, returning `401` on invalid/expired/revoked) and `GET /api/v1/homework/my-session` (JWT `STUDENT` access, returning `401`/`403`/`404`).
  - Synchronized `backend/openapi.json` (21 paths), `.env.example`, and added unit + integration tests (`tests/unit/test_homework_packs_and_sanitizer.py`, `tests/integration/test_homework_session_api.py`).

### Added - 2026-12-07 (HW-QA-01 — Agente 3: Deberes Inteligentes)
- **Pedagogical Calibration Benchmark & Teacher Review Exporters (`ai_service/app/evals/homework_benchmark.py`, `ai_service/evals/run_homework_benchmark.py`)**:
  - Built CLI runner generating calibration batches across the 3 real GET 3 calibration weeks (`Semana A`: `GET3-U2 + GET3-BM1`, `Semana B`: `GET3-U4 + GET3-BM2`, `Semana C`: `GET3-BM4`) in all 3 learning bands (`support`, `core`, `plus`) with recycled SRS items.
  - Added automated and human-teacher-review KPI scoring against `HW-QA-01` targets (`approval_rate_pct >= 90%`, `pedagogical_error_rate_pct < 5%`), band differentiation summaries, real & projected `gemini-3.5-flash` cost per pack (`€0.000986/pack`), and `--strict-exit` CI enforcement.
  - Built printable, XSS-escaped HTML5, Markdown, and JSON exporters with teacher-only band privacy banners and per-exercise review checkboxes, generating reference calibration artifacts in `ai_service/evals/reports/get3_calibration_report.{html,md,json}`.
- **Calibration Refinements & Frozen Regression Suite**:
  - Updated `guardrails.py` to apply `max_cloze_chars` to `ShortTextClozeExercise.prompt` so Cambridge A1 Movers Part 5 reading stories stay intact without relaxing prompt caps on other archetypes, and updated `mock_generator.py` to prioritize exact band-matched `few_shot_examples`.
  - Froze automated pedagogical regression tests in `ai_service/tests/unit/test_homework_benchmark_regression.py` (126/126 `ai_service` tests passing, 95% coverage on `HW-QA-01` modules, 0 `ruff` and `mypy --strict` errors).

### Added - 2026-12-07 (HW-AI-02 — Agente 3: Deberes Inteligentes)
- **LangGraph Homework Generator Pipeline (`ai_service/app/graphs/homework_generator/`)**:
  - Built 4-node `homework_generator_graph` (`HomeworkGraphState`) strictly isolated from the Writing pipeline (`app/graph/`):
    1. `prepare_syllabus_context`: Versioned prompt builder (`PROMPT_VERSION = "hw_gen_v1.0"`) injecting exclusively `weekly_items`, `srs_review_items`, `common_traps`, band-specific `scaffolding_rules`, and `few_shot_examples`, while redacting any accidental PII in `teacher_notes` / `previous_prompts_to_avoid` via `PIISanitizer`.
    2. `generate_pack`: ZDR-enforced (`ZDRClientManager`, `enforce_zdr_policy`) structured JSON invocation supporting `gemini`, `openai` (`store=False`), and curriculum-aware offline `mock` mode, accumulating `input_tokens`, `output_tokens`, `estimated_cost_usd`, and `estimated_cost_eur` (`BE-14`) across retries.
    3. `deterministic_validator`: Pure-Python validation (0 LLM calls) enforcing `HomeworkPackOutput` schema, exact `exercise_count`, syllabus code boundary, `allowed_archetypes`, ~70/30 daily mix and balanced Friday Mini-Quiz coverage, prompt deduplication against `previous_prompts_to_avoid`, age-based length limits, and zero PII leakage.
    4. `pedagogical_guardrail`: Enforces child safety, encouraging tone, zero free chat, zero band-label leakage, British English compliance, GET 3 common traps (`mustn't` vs `don't have to`, `on + day`, Movers Part 5 1–3 words), and `support | core | plus` differentiation.
  - Configured bounded feedback-driven retry cycle (`MAX_RETRIES = 2`), raising structured `HomeworkGenerationError` (HTTP `502`) if retries are exhausted without emitting unsafe or malformed packs.
- **Internal Service Authentication & Endpoint (`ai_service/app/core/internal_auth.py`, `app/api/v1/endpoints/homework.py`)**:
  - Exposed `POST /internal/homework/generate` (and `/internal/v1/homework/generate`) protected by constant-time `verify_internal_api_key` (`X-Internal-API-Key` / `Authorization: Bearer`, fail-closed in `production`).
  - Added additive EUR cost helpers (`USD_TO_EUR_RATE`, `usd_to_eur`, `calculate_cost_eur`) in `ai_service/app/core/token_counter.py` and synchronized `ai_service/openapi.json` and `ai_service/README.md`.
  - Added 23 unit and integration tests (`tests/unit/test_homework_generator_graph.py`, `tests/integration/test_homework_api.py`): 121/121 `ai_service` tests passing (88% coverage across new modules) and 63/63 `backend` tests passing, with 0 `ruff` and `mypy --strict` errors.

### Added - 2026-12-07 (HW-AI-01 — Agente 3: Deberes Inteligentes)
- **Closed-Archetype Exercise & Pack Contracts (`ai_service/app/schemas/homework.py`)**:
  - Defined `BaseExercise` (`extra="forbid"`) and discriminated union `ExerciseUnion` strictly limited to the 7 closed interactive archetypes (`MultipleChoiceExercise`, `DialogueResponseExercise`, `FillBlankBankExercise`, `WordUnscrambleExercise`, `BucketSortExercise`, `ShortTextClozeExercise`, `PhonicsSoundMatchExercise`) to enforce zero free chat with minors.
  - Added strict `@model_validator` guards rejecting out-of-range option indices, duplicate/blank options, missing `___` placeholders or mismatched `word_bank`, misaligned `WordUnscramble` tokens, invalid `BucketSort` labels/item counts, non-consecutive or mismatched `[1]..[n]` markers in `ShortTextCloze`, and Movers Part 5 answers exceeding 3 words.
  - Defined zero-PII `HomeworkGenerationRequest`, `HomeworkProfileContext`, `CurriculumItemPromptContext`, `HomeworkTokenUsage` (EUR/USD cost tracking for `BE-14`), and `HomeworkPackOutput` (unique `exercise_id` guard).
- **Decoupled Cross-Stack Replication & Parity Verification**:
  - Replicated exact contracts in `backend/app/homework/exercise_schemas.py` (re-exported in `backend/app/homework/schemas.py` without importing `ai_service`) and `frontend/src/features/homework/types/exercises.ts` (strict TypeScript union, 0 `any`).
  - Verified 100% JSON Schema parity between `ai_service` and `backend`, GET 3 `few_shot_examples` compatibility, and 173/173 passing tests across `ai_service` (98, 95% coverage on `app/schemas/homework.py`), `backend` (63), and `frontend` (12) with 0 lint/mypy/tsc errors.

### Added - 2026-12-07 (HW-FE-01 — Agente 3: Deberes Inteligentes)
- **Isolated Homework Frontend Module (`frontend/src/features/homework/`)**:
  - Defined strict TypeScript contracts (`types/homework.ts`, 0 `any`) synchronized 1:1 with `HW-BE-02` Pydantic schemas, plus pure Monday-snapping date helpers (`utils/weekUtils.ts`) and curriculum search/coverage/optimistic-band helpers (`utils/treeUtils.ts`).
  - Implemented `HttpHomeworkApiClient` (`api/homeworkApi.ts`) consuming `/api/v1/homework/*` with Bearer JWT auth and structured `HomeworkApiError` (`StandardErrorResponse` parsing), alongside a DEV-only zero-PII preview client (`api/homeworkPreviewClient.ts`) disabled in production builds.
- **Teacher Weekly Checklist & Private Learning Bands UI (`HW-FE-01`)**:
  - Added `"Deberes IA"` navigation entry exclusively to `ADMIN` and `TEACHER` sections in `frontend/src/components/layout/Sidebar.tsx` and role-guarded `/homework` route in `frontend/src/routes/AppRoutes.tsx` (`STUDENT` redirected to `/dashboard`).
  - Built `WeeklyLogChecklistPage.tsx`, `CurriculumUnitAccordion.tsx`, and `PublishWeeklyLogModal.tsx`: course & Monday week selectors, collapsible tree by tabs (`Libro / Booklet`, `Bridging`, `Phonics`) and term (`T1–T3`), instant search, discreet `"Ya visto en semana X"` badges, optional `"Foco o error frecuente de esta semana"` notes, `"Guardar borrador"` and `"Publicar deberes de la semana"` with confirmation summary modal, and complete `Loading` / `Empty` / `Error` / `Success` UI states.
  - Built `CourseBandsDrawer.tsx`: private `Support / Core / Plus` segmented control per student with optimistic updates, automatic rollback on server error, and permanent disclaimer (*"Uso interno docente: esta banda nunca es visible para alumnos ni familias"*).
- **Frontend Automated Verification**:
  - Added `npm test` (`esbuild` + Node 20 `node --test`) with 11 automated tests in `frontend/tests/homework.test.tsx` (11/11 passing, `tsc -b && vite build` clean with 0 errors).

### Added - 2026-12-07 (HW-BE-02 — Agente 3: Deberes Inteligentes)
- **Reusable JWT Bearer Auth & RBAC (`backend/app/core/security.py`, `config.py`, `exceptions.py`)**:
  - Implemented zero-dependency RFC 7519 HS256 JWT helpers (`create_access_token`, `decode_access_token`) with constant-time HMAC-SHA256 verification and zero-PII claims (`sub`, `role`, `type`, `iat`, `exp`).
  - Added FastAPI dependencies `get_current_user` (authoritative active-user lookup in DB, `401 Unauthorized` with `WWW-Authenticate: Bearer`) and `require_role(*allowed_roles)` (`403 Forbidden`).
  - Added standardized domain exceptions `BadRequestError` (`400`), `AuthenticationError` (`401`), `AuthorizationError` (`403`), and `ConflictError` (`409`) with optional response headers.
- **Homework REST API — Curriculum Catalog, Private Bands & Weekly Class Logs (`backend/app/homework/`)**:
  - `GET /api/v1/homework/curriculum/profiles`: Lists multi-level curriculum profiles ordered by `code`.
  - `GET /api/v1/homework/curriculum/profiles/{profile_id}/tree`: Returns ordered `units -> items` tree with optional `?course_id={id}` annotation (`covered_weeks`) showing prior weeks in which each item was logged.
  - `GET /api/v1/homework/courses/{course_id}/roster` & `PATCH /api/v1/homework/courses/{course_id}/enrollments/{student_id}/band`: Private roster and `support | core | plus` band updates strictly limited to `ADMIN` and assigned `TEACHER` (`course_teachers`), keeping `learning_band` excluded from `CourseEnrollmentPublicSchema` and student responses.
  - `POST /api/v1/homework/weekly-logs`, `GET /api/v1/homework/weekly-logs?course_id={id}`, `GET /api/v1/homework/weekly-logs/{log_id}`, `PATCH /api/v1/homework/weekly-logs/{log_id}`, and `POST /api/v1/homework/weekly-logs/{log_id}/publish`: Full draft/published weekly class log lifecycle with `(course_id, week_start_date)` uniqueness (`409`), profile-item validation (`400`), $\ge 1$ item publish guard (`409`), UTC `published_at`, and decoupled zero-PII `on_weekly_log_published` hook prepared for Celery in `HW-BE-03`.
- **OpenAPI & Verification**:
  - Synchronized `backend/openapi.json` (19 paths) and `.env.example` (JWT variables).
  - Added 11 unit and integration tests (`tests/unit/test_security_auth.py`, `tests/integration/test_homework_api.py`): 60/60 backend tests passing, 98% coverage across `app/homework/*` + `app/core/security.py` + `app/core/exceptions.py`, 0 `ruff` and `mypy --strict` errors.

### Added - 2026-12-05 (HW-DATA-01 — Agente 3: Deberes Inteligentes)
- **Multi-Level Curriculum Seed Contract (`backend/app/homework/seeds/schema.py`)**:
  - Defined Pydantic v2 `CurriculumSeedSchema`, `CurriculumProfileSeedSchema`, `CurriculumUnitSeedSchema`, `CurriculumItemSeedSchema`, and `AllowedArchetype` (closed set of 7 interactive archetypes).
  - Enforced code uniqueness, `paired_unit_code` integrity, `recycles_item_codes` referential integrity (no unknown or self references), valid learning band keys (`support | core | plus`), and `age_max >= age_min`.
- **Authentic GET 3 Curriculum Seed (`backend/app/homework/seeds/get3_curriculum.json`)**:
  - Populated zero-PII curriculum dataset directly from Get Idiomas' *Team Up Now 3* Booklet, Bridging Modules 1–4, and Mixed-Ability Teacher Guide: 1 profile (`GET_3`), 12 units across Terms 1–3 (`GET3-U1`, `GET3-U5`, `GET3-U2`, `GET3-BM1`, `GET3-U4`, `GET3-BM2`, `GET3-U3`, `GET3-U6`, `GET3-BM3`, `GET3-U7`, `GET3-U8`, `GET3-BM4`), and 35 atomic items with `target_content`, Spanish-speaker `common_traps`, 3-band `scaffolding_rules`, closed-archetype `few_shot_examples`, and `recycles_item_codes`.
- **Idempotent Upsert Loader & CLI (`backend/app/homework/seeds/loader.py`)**:
  - Implemented `python -m app.homework.seeds.loader --file <ruta.json> [--dry-run]` performing strict upsert by `code` with canonical JSON diffing, selective `CurriculumItem.version += 1` only on real content changes, UUID preservation, and zero-delete protection for `WeeklyClassLog` (`weekly_log_items`).
  - Added 12 unit/CLI tests in `backend/tests/unit/test_homework_seeds.py` (49/49 backend tests passing, 99% coverage in `app/homework/seeds/`, 0 `ruff` and `mypy --strict` errors).

### Added - 2026-12-03 (HW-BE-01 — Agente 3: Deberes Inteligentes)
- **Isolated Homework Backend Module (`backend/app/homework/`)**:
  - Created isolated package with `models.py`, `schemas.py`, `repositories.py`, `services.py`, `routers.py`, and `seeds/`.
  - Mounted `/api/v1/homework` router in `backend/app/api/v1/router.py` with `GET /api/v1/homework/health`.
- **Multi-Level Curriculum & Weekly Class Log Persistence (`HW-BE-01`)**:
  - Implemented SQLAlchemy 2.x models `CurriculumProfile`, `CurriculumUnit`, `CurriculumItem`, `WeeklyClassLog`, and normalized bridge table `WeeklyLogItem` (`weekly_log_items`) inheriting UUID v4 PK and UTC timestamps.
  - Added canonical shared academic models `User`, `Course` (nullable `curriculum_profile_id` FK), `CourseTeacher`, and `CourseEnrollment` (private `learning_band`: `support | core | plus`, default `core`, `NOT NULL`) in `backend/app/models/academic.py`.
  - Separated Pydantic v2 enrollment schemas (`CourseEnrollmentPublicSchema` never exposes `learning_band`; `CourseEnrollmentTeacherSchema` reserved for `ADMIN`/`TEACHER`).
  - Added reversible Alembic migration `003_create_homework_curriculum_and_academic_tables.py` (`upgrade head` / `downgrade -1`) without modifying Writing tables.
  - Synchronized `backend/openapi.json` and added unit + integration tests (37/37 backend tests passing, 100% coverage in `app/homework/`, 0 `ruff` and `mypy --strict` errors).

### Added - 2026-11-22 (TASK-2.3 - BE-14 / RF-10)
- **Token Consumption Measurement & Cost Engine (`BE-14 / RF-10`)**:
  - Deterministic BPE token counter `ai_service/app/core/token_counter.py` supporting standard tokenizer boundaries and official rate cards (`gpt-4o`, `gpt-4o-mini`, `claude-3-5-sonnet`, `gemini-1.5-pro`, `mock`).
  - Added `TokenUsageMetrics` schema and enriched `EvaluationResponse` with `token_usage` metrics (`prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`, `model_name`).
  - Added endpoint `POST /internal/v1/consumption/estimate` in `ai_service` for pre-evaluation cost estimation.
- **Relational Consumption Persistence & Budget Management (`BE-14`)**:
  - Database entities `TokenUsageRecord`, `TokenBudgetConfig`, and `TokenAlertLog` in `backend/app/models/consumption.py`.
  - Reversible Alembic migration `002_create_token_usage_and_budget_tables.py` creating tables, foreign keys, and indexes for analytics queries.
  - Core manager `backend/app/core/consumption.py` handling immutable record creation, multi-dimensional aggregation summaries (`by_model`, `by_operation`), active budget monitoring, and pre-flight checks.
- **Reactive Spending Alerts & Pre-Flight Check (`RF-10`)**:
  - Automated threshold evaluation generating `WARNING` alerts (at 80% budget consumption) and `CRITICAL` alerts (at 100% budget consumption) with 24-hour deduplication to prevent notification fatigue.
  - Endpoints in `backend/app/api/v1/endpoints/consumption.py`:
    - `POST /api/v1/consumption/records`: Record usage and evaluate budget thresholds.
    - `GET /api/v1/consumption/records`: Paginated retrieval of recent usage records.
    - `GET /api/v1/consumption/summary`: Aggregated token volumes and costs by model and operation.
    - `GET /api/v1/consumption/budget`: Real-time budget headroom and status.
    - `POST /api/v1/consumption/budget`: Administrative configuration of budget limits and alert thresholds.
    - `GET /api/v1/consumption/alerts`: Query alert logs with acknowledgment filter.
    - `POST /api/v1/consumption/alerts/{alert_id}/acknowledge`: Administrative acknowledgment of alerts.
    - `GET /api/v1/consumption/check`: Pre-flight check endpoint for workers (`can_proceed=False` when status is `EXCEEDED`).
- **Architecture Documentation & Testing**:
  - Architecture Decision Record `ADR-006` (Token Consumption Measurement, Budgeting and Reactive Spending Alerts).
  - Test suite expanded to 117 total tests (87 in `ai_service`, 30 in `backend`) with 88.5% global coverage and 0 typing errors (`mypy --strict`).

### Added - 2026-11-19 (TASK-2.2 - SEC-01)
- **Zero Data Retention (ZDR) Enforcement & Provider Governance (`SEC-01`)**:
  - Module `ai_service/app/core/zdr.py` with `ZDRClientManager` enforcing mandatory non-retention policies across LLM providers (`store: false` for OpenAI, zero-retention metadata for Anthropic, data governance headers for Gemini).
  - Runtime compliance validation asserting that no call can persist student essays or photos externally, raising `ZDRViolationError` on non-compliant configurations.
  - Context manager `enforce_zdr_policy()` ensuring isolated inference blocks cannot bypass privacy policies.
- **Personally Identifiable Information (PII) Sanitization Filter (`SEC-01`)**:
  - High-precision regex and checksum engine `ai_service/app/core/sanitizer.py` detecting and redacting: student names, epistolary greetings/signatures, emails, phone numbers, Spanish DNI/NIE with modulo-23 letter validation, passports, institutions ("Get Idiomas", schools), instructors, physical addresses, and 5-digit postal codes.
  - Preserves formulaic Cambridge greetings ("Dear Sir or Madam", "Dear Editor") without false positives.
  - Generates non-reversible SHA-256 value hashes for auditability without storing raw personal data.
  - Full integration into LangGraph `context_prep_node` and exposure of sanitization metrics (`sanitized_pii_count`, `pii_types_detected`) in `EvaluationResponse`.
- **GDPR Minor Protection & Right to Erasure Framework (`SEC-01 / RF-03`)**:
  - Module `core/gdpr.py` (available in both `ai_service` and `backend`) implementing age validation under GDPR Art. 8 and Spanish LOPDGDD Art. 7 (14-year legal threshold for autonomous digital consent).
  - Validation of parental/legal guardian consent records (`GuardianConsentSchema`) with status, verification method, and document hash tracking.
  - Right to Erasure utility (`execute_right_to_erasure`) executing irreversible text anonymization, dispatching photograph purge directives, and issuing cryptographically verifiable `ErasureCertificate` records.
- **RESTful Privacy Endpoints & Contracts**:
  - `POST /internal/v1/privacy/sanitize`: Standalone text sanitization with detailed redaction items.
  - `GET /internal/v1/privacy/status`: Real-time ZDR compliance status and injected headers audit.
  - `POST /internal/v1/privacy/validate-minor-consent`: Minor age and guardian authorization verification.
  - `POST /internal/v1/privacy/right-to-erasure`: Cryptographic Right to Erasure execution.
  - Synchronized Pydantic schemas in `backend/app/schemas/privacy.py` and `ai_service/app/schemas/privacy.py`.
  - Synchronized OpenAPI 3.1 specification at `ai_service/openapi.json`.
  - Architecture Decision Record: `ADR-005` (Zero Data Retention & Minor Privacy Protection Framework).
  - Automated test suite expanded to 103 total tests passing (80 in ai_service, 23 in backend) with 86.2% global coverage and 0 typing errors (`mypy --strict`).

### Added - 2026-11-17 (TASK-2.1 - QA-01 / AI-04 Lite)
- **Multimodal OCR & Literal Transcription Engine (`AI-04 Lite`)**:
  - Image processing module `image_processing.py` with EXIF metadata stripping (purging GPS, device, and timestamps for GDPR compliance on minor submissions) and format normalization (JPEG, PNG, WEBP).
  - LangGraph node `ocr_transcription_node` enforcing the **Literal OCR Principle**: strictly preserves all spelling, grammatical, punctuation, and structural errors made by the student without autocorrecting.
  - Evaluation pipeline extended to 8 nodes in `StateGraph` accepting Base64 images or digital text, tracking `ocr_applied`, `ocr_confidence`, and `extracted_text`.
- **Benchmark & Testing Harness (`QA-01`)**:
  - Mathematical metrics engine `metrics.py` computing Mean Absolute Error (MAE), MSE, exact band match rate, and $\pm 1$ band concordance.
  - Interactive CLI console runner (`ai_service/app/benchmark/cli.py` & `ai_service/scripts/run_benchmark.py`) for evaluating single handwritten images or running batch benchmarks with rich terminal display and exports.
  - Calibrated benchmark dataset (`ai_service/data/benchmark/dataset.json`) with 60 representative writing samples across B1, B2, C1, C2 and all 7 task genres (Essay, Article, Email, Review, Report, Story, Proposal) with teacher ground-truth scores.
  - Benchmark empirical results achieving $\text{MAE} = 0.306$ bands (exceeding target $\le 0.50$) and $99.6\%$ concordance in $\pm 1$ band (exceeding target $\ge 80.0\%$).
  - Architecture Decision Record: `ADR-004` (Multimodal Literal OCR & Benchmark Validation Harness).
  - Test suite extended to 70 total tests passing at 86.5% global code coverage (92% backend, 81% ai_service) with strict typing (`mypy --strict`).

### Added - 2026-11-17 (TASK-1.3 - AI-03 / BE-06)
- **Reusable Rubrics Module (`BE-06`)**:
  - SQLAlchemy 2.0 declarative models `Rubric` and `RubricCriterion` with UUID v4 primary keys, UTC timestamps, JSONB descriptors, and cascade deletes.
  - Reversible Alembic migration `001_create_rubrics_and_criteria.py` for `rubrics` and `rubric_criteria` tables.
  - RESTful endpoints under `/api/v1/rubrics`: list with CEFR level filter and pagination, get by ID, create rubric, and add criteria.
  - Default Cambridge B2 First and C1 Advanced seed templates with complete official descriptors for *Content*, *Communicative Achievement*, *Organisation*, and *Language* across Bands 0 to 5.
  - Deterministic institutional score calculation mapping raw score (0-20) to decimal grade (0.0-10.0) without exposing registered trademarks.
  - Synchronized OpenAPI definition at `backend/openapi.json`.
- **AI Service Rubric Evaluation & Feedback Engine (`AI-03`)**:
  - New LangGraph node `rubric_eval` evaluating Cambridge 4-band criteria (0-5 scale) with textual justifications and word length tolerance checking ($\pm 10\%$).
  - New LangGraph node `feedback_gen` generating structured Spanish pedagogical feedback: overall summary, 2-4 strengths, 2-4 areas for improvement, and exactly 3 actionable tips.
  - Pipeline extension to 7 nodes in `StateGraph` with typed state preservation (`EvaluationState`) and enhanced validator checks (`validator_node`).
  - Response contract update in `EvaluationResponse` with `rubric_evaluation` and `feedback` schemas.
  - Synchronized OpenAPI definition at `ai_service/openapi.json`.
  - Architecture Decision Record: `ADR-003` (Cambridge Rubrics & Pedagogical Scoring Engine).
  - 56 total automated unit and integration tests passing at 93.3% global code coverage (92% backend, 94% ai_service) with strict typing (`mypy --strict`).

### Added - 2026-11-15 (TASK-1.2 - AI-01 / AI-02)
- **AI Service & LangGraph Engine**:
  - Isolated microservice in `/ai_service` built with FastAPI and LangGraph `StateGraph`.
  - Typed state pipeline (`EvaluationState`) with 5 specialized nodes: context preparation, writing analysis, exemplar generation, AI detector, and schema validator.
  - PII masking and anonymization (emails, phone numbers) prior to prompt evaluation.
  - Structured mistake detection for orthography, grammar, punctuation, and lexis with exact character offsets (`start_index`, `end_index`), quotes, and Spanish explanations.
  - Band 5 exemplar rewrite generation preserving candidate arguments while elevating lexical/syntactic cohesion.
  - Synthetic AI text detection with probability score, confidence rating, and "Posible texto generado por IA" alert.
  - Schema validation with conditional self-repair/retry loop (up to 2 retries).
  - Versioned Cambridge prompt guidelines for B2 First and C1 Advanced.
  - Zero Data Retention (ZDR) configuration and containerization in `docker-compose.yml`.
  - Automated test suite with 27 unit/integration tests passing at 94% code coverage and strict typing (`mypy --strict`).
  - Architecture Decision Record: `ADR-002` (LangGraph Evaluation Pipeline & AI Detection).

### Added - 2026-11-15 (TASK-1.1 - BE-01 / BE-02)
- **Core Backend Architecture**:
  - FastAPI modular application factory with CORS middleware and structured lifespan manager.
  - Asynchronous SQLAlchemy 2.0 database engine and session management with `asyncpg`.
  - Abstract `BaseModel` providing UUID v4 primary keys (`UUIDPrimaryKeyMixin`) and UTC timezone-aware timestamps (`TimestampMixin`).
  - Structured JSON logging (`JSONFormatter`) with timestamp and sanitized error metadata.
  - Standardized error response handling (`AppException`, `StarletteHTTPException`, `RequestValidationError`, `Exception`) returning canonical `{ "detail": { "error_code", "message", "details" } }` format.
  - Health check endpoints: `GET /health` and `GET /api/v1/health` with active DB ping and degraded-mode resilience.
  - Async database migrations environment initialized with Alembic (`backend/alembic/env.py`).
  - Containerization infrastructure: `backend/Dockerfile` (Python 3.12-slim) and root `docker-compose.yml` (PostgreSQL 16, Redis 7, Backend service on `get_network`).
  - Automated test suite with 12 unit and integration tests passing with 93% code coverage and strict typing (`mypy --strict`).
  - Architecture Decision Record: `ADR-001` (Backend Async Architecture & Model Conventions).
