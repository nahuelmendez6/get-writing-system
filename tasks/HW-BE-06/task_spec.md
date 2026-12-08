# Task Specification: HW-BE-06 — Automatización (Celery Beat), Alertas Docentes y Entrega a Familias

## 1. Metadata
- **Task ID**: `HW-BE-06`
- **Backlog Reference**: `HW-BE-06` (FASE 4 — TAREA 4.3 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/`, `backend/app/core/celery_app.py`, `backend/app/core/config.py`, `docker-compose.yml`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/`)
  - `HW-PRINCIPLE-1.2` (Comunicación desacoplada HTTP interno hacia `ai_service` para `family_summary_graph`)
  - `HW-PRINCIPLE-1.3` (Automatización asíncrona vía Celery Beat en `Europe/Madrid`)
  - `HW-PRINCIPLE-1.5` (Privacidad de bandas y cero PII en enlaces públicos de familias `/family-report/{share_token}`)
  - `HW-PRINCIPLE-1.6` (Transparencia docente total — Vista Espejo y preservación inmutable de `summary_json`)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Completar la automatización semanal autónoma, idempotente y auditable con Celery Beat (`Europe/Madrid`), la detección de alertas docentes individuales y grupales (`TeacherAlert`), la persistencia y entrega de resúmenes semanales para familias (`WeeklyFamilySummary`) y todos los endpoints REST de seguimiento docente, Vista Espejo e informe público móvil para padres.

---

## 3. Implementation Details

### 3.1. Database Changes & Alembic Migration `007`
- `Course.auto_send_family_summary` (`Boolean`, default `False`, `NOT NULL`).
- `TeacherAlert` (`teacher_alerts`): `course_id`, `weekly_log_id`, `student_id` (nullable), `curriculum_item_id` (nullable), `alert_type` (`inactive_student | high_error_student | high_error_group`), `severity` (`warning | high`), `message`, `payload_json`, `resolved_at`, `resolved_by`.
- `WeeklyFamilySummary` (`weekly_family_summaries`): `student_id`, `weekly_log_id`, `summary_json` (immutable AI output), `share_token_hash` (unique SHA-256), `status` (`draft | approved | sent`), `teacher_edited_json` (nullable), `sent_at`, `opened_at`, `open_count`, `UniqueConstraint(weekly_log_id, student_id)`.
- Reversible migration `007_create_teacher_alerts_and_family_summaries.py`.

### 3.2. Celery Beat Schedules (`Europe/Madrid`)
- Nightly pre-generation (`03:00` Tue–Fri): pre-generates active students' next daily pack with updated SRS (and `friday_quiz` on Fridays).
- Alert evaluation (`20:00` Wed & `10:00` Sat): idempotently creates `inactive_student`, `high_error_student` (>60% error with >=3 attempts), and `high_error_group` (>40% class failing same `CurriculumItem`).
- Sunday family summaries (`11:00` Sun): calls `POST /internal/homework/family-summary` per active student, logs `BE-14` tokens, saves in `draft` (or `sent` if `course.auto_send_family_summary=True`).

### 3.3. REST Endpoints
- `GET /api/v1/homework/courses/{course_id}/dashboard?weekly_log_id={id}`
- `GET /api/v1/homework/courses/{course_id}/students/{student_id}/mirror?weekly_log_id={id}`
- `GET /api/v1/homework/alerts` & `PATCH /api/v1/homework/alerts/{alert_id}/resolve`
- `GET /api/v1/homework/family-summaries`
- `PATCH /api/v1/homework/family-summaries/{summary_id}`
- `POST /api/v1/homework/family-summaries/{summary_id}/send`
- `GET /api/v1/homework/family-report/{share_token}` (increments `open_count` & sets `opened_at`, zero PII / zero `learning_band`)
