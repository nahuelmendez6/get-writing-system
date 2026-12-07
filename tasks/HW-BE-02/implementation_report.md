# Implementation Report: HW-BE-02 — API REST de Catálogo Curricular, Bandas Privadas y Parte Semanal

## 1. Metadata
- **Task ID**: `HW-BE-02`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Status**: `COMPLETED`

---

## 2. Summary of Changes
Se implementó la capa REST completa de FASE 1 del módulo aislado **Agente 3: Deberes Inteligentes** bajo `/api/v1/homework`, junto con autenticación Bearer JWT (HS256) y control de acceso basado en roles y titularidad de curso (`get_current_user`, `require_role` y verificación contra `course_teachers`):

1. **Autenticación y RBAC reutilizable (`backend/app/core/security.py`, `config.py`, `exceptions.py`)**:
   - Configuración JWT en `Settings` (`JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`).
   - Excepciones de dominio estandarizadas (`BadRequestError` 400, `AuthenticationError` 401 con `WWW-Authenticate: Bearer`, `AuthorizationError` 403, `ConflictError` 409) integradas con `StandardErrorResponse`.
   - `create_access_token` y `decode_access_token` (RFC 7519 HS256 sobre librería estándar Python con verificación en tiempo constante, sin dependencias externas nuevas y cero PII en claims).
   - `get_current_user` (validación autoritativa de usuario activo en BD) y `require_role(*allowed_roles)`.
2. **Contratos Pydantic v2 (`backend/app/homework/schemas.py`)**:
   - Catálogo curricular: `CurriculumProfileSummarySchema`, `ItemCoveredWeekSchema`, `CurriculumItemTreeSchema`, `CurriculumUnitTreeSchema`, `CurriculumProfileTreeSchema`.
   - Bandas privadas y roster: `LearningBandUpdateRequest`, `CourseRosterStudentSchema`, `CourseRosterResponse` (preservando `CourseEnrollmentPublicSchema` sin `learning_band` y `CourseEnrollmentTeacherSchema` con `learning_band`).
   - Partes semanales: `WeeklyClassLogCreateRequest`, `WeeklyClassLogUpdateRequest`, `WeeklyClassLogPublishResponse`.
3. **Capa de Repositorios y Servicios (`backend/app/homework/repositories.py`, `services.py`)**:
   - `CourseHomeworkRepository`: lookup de cursos, verificación `is_teacher_assigned` en `course_teachers`, listado de roster ordenado y consulta de matrículas.
   - `CurriculumRepository.get_items_by_ids` y `WeeklyClassLogRepository` (`get_by_id`, `get_item_coverage_for_course`, `replace_log_items`).
   - `HomeworkCurriculumService`: verificación estricta de titularidad docente (`assert_course_access`), árbol curricular con anotación cronológica `covered_weeks` para `course_id` opcional, gestión de `learning_band`, validación de unicidad semanal (`409`), validación de pertenencia al perfil del curso (`400`), edición controlada en borrador/publicado y publicación con hook desacoplado `on_weekly_log_published` (sin PII) listo para Celery en `HW-BE-03`.
4. **Endpoints REST (`backend/app/homework/routers.py`)**:
   - `GET /api/v1/homework/curriculum/profiles`
   - `GET /api/v1/homework/curriculum/profiles/{profile_id}/tree`
   - `GET /api/v1/homework/courses/{course_id}/roster`
   - `PATCH /api/v1/homework/courses/{course_id}/enrollments/{student_id}/band`
   - `POST /api/v1/homework/weekly-logs`
   - `GET /api/v1/homework/weekly-logs?course_id={id}`
   - `GET /api/v1/homework/weekly-logs/{log_id}`
   - `PATCH /api/v1/homework/weekly-logs/{log_id}`
   - `POST /api/v1/homework/weekly-logs/{log_id}/publish`

---

## 3. Files Created & Modified
- **Created**:
  - `backend/app/core/security.py`
  - `backend/tests/unit/test_security_auth.py`
  - `backend/tests/integration/test_homework_api.py`
- **Modified**:
  - `backend/app/core/config.py`
  - `backend/app/core/exceptions.py`
  - `backend/app/homework/schemas.py`
  - `backend/app/homework/repositories.py`
  - `backend/app/homework/services.py`
  - `backend/app/homework/routers.py`
- **Migrations Created**: None (all tables created in `003`).

---

## 4. Preflight Checks
- `ruff format` & `ruff check .`: **PASS** (0 errors)
- `mypy app tests` (`strict = true`): **PASS** (0 issues in 54 source files)
- `pytest`: **PASS** (60/60 tests passing, 0 regressions in Writing)
