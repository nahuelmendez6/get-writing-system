# Task Specification: HW-BE-02 — API REST de Catálogo Curricular, Bandas Privadas y Parte Semanal

## 1. Metadata
- **Task ID**: `HW-BE-02`
- **Backlog Reference**: `HW-BE-02` (FASE 1 — TAREA 1.3 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/` + dependencias reutilizables de autenticación/RBAC en `backend/app/core/security.py`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/` sin alterar Writing)
  - `HW-PRINCIPLE-1.5` (Privacidad estricta de `learning_band` y menores — solo `ADMIN` y `TEACHER` asignado)
  - `HW-PRINCIPLE-1.6` (Transparencia docente y persistencia auditable de partes semanales)
  - `HW-BE-02` (API REST de catálogo curricular, bandas privadas y parte semanal)
- **Author**: Planner Agent
- **Date**: `2026-12-07`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Exponer la capa REST completa de FASE 1 del módulo aislado **Agente 3: Deberes Inteligentes** bajo `/api/v1/homework`, permitiendo que docentes asignados y administradores:

1. **Consulten el catálogo curricular multi-nivel** (listado de perfiles y árbol ordenado `unidades → ítems`, anotando en qué semanas previas fue trabajado cada ítem para un `course_id` opcional).
2. **Gestionen las bandas de aprendizaje privadas (`support | core | plus`)** por alumno dentro de un curso mediante listado de roster y actualización de banda, garantizando estrictamente que `learning_band` nunca sea accesible para alumnos ni expuesto en esquemas públicos.
3. **Creen, consulten, editen y publiquen partes semanales (`WeeklyClassLog`)** con validación de unicidad semanal `(course_id, week_start_date)`, pertenencia curricular, validación de $\ge 1$ ítem al publicar y un hook desacoplado (`on_weekly_log_published`) listo para disparar Celery en `HW-BE-03`.
4. **Apliquen autenticación JWT Bearer y RBAC con titularidad de curso** (`get_current_user` y `require_role`) en `backend/app/core/security.py`, reutilizable tanto por Homework como por el futuro track de Writing (`BE-03`), con cobertura completa de tests de autorización (`401`, `403`, `404`, `409`, `422`).

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Dependencies
- **Modelos disponibles (`HW-BE-01`, `COMPLETED`)**:
  - `backend/app/models/academic.py`: `User`, `UserRole`, `Course`, `CourseTeacher`, `CourseEnrollment`, `EnrollmentStatus`, `LearningBand`.
  - `backend/app/homework/models.py`: `CurriculumProfile`, `CurriculumUnit`, `CurriculumItem`, `WeeklyClassLog`, `WeeklyLogItem`, `WeeklyLogStatus`.
- **Dataset curricular (`HW-DATA-01`, `COMPLETED`)**:
  - `backend/app/homework/seeds/get3_curriculum.json` y `backend/app/homework/seeds/loader.py`.
- **Infraestructura Core**:
  - `backend/app/core/config.py`: `Settings` (`pydantic-settings`).
  - `backend/app/core/exceptions.py`: `AppException`, `NotFoundError`, `setup_exception_handlers` (formato uniforme `StandardErrorResponse`).
  - `backend/app/core/database.py`: `get_db_session`.
  - `backend/app/api/v1/router.py`: `/api/v1/homework` ya montado.

### 3.2. Auth / RBAC Dependency (`BE-03` paused)
- Dado que `TASK-3.1` (`BE-03`) en el track de Writing está pausado, `get_current_user` y `require_role` aún no existen en `backend/app/core/`.
- Se implementa `backend/app/core/security.py` sin añadir dependencias externas pesadas, utilizando JWT estándar RFC 7519 HS256 sobre la librería estándar de Python (`hmac`, `hashlib`, `base64`, `json`, `datetime`) con verificación en tiempo constante (`hmac.compare_digest`), validación estricta de `alg`, `exp`, `type == "access"` y consulta autoritativa de `User` activo en PostgreSQL.
- Se añaden parámetros de configuración JWT a `backend/app/core/config.py` (`JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`) y excepciones de dominio estándar (`AuthenticationError` 401, `AuthorizationError` 403, `ConflictError` 409, `BadRequestError` 400) a `backend/app/core/exceptions.py`.

### 3.3. Reusable Assets
- `CourseEnrollmentPublicSchema` y `CourseEnrollmentTeacherSchema` ya definidos en `backend/app/homework/schemas.py`.
- `CurriculumRepository` y `WeeklyClassLogRepository` ya iniciados en `backend/app/homework/repositories.py`.
- `HomeworkCurriculumService` ya iniciado en `backend/app/homework/services.py`.

---

## 4. Implementation Details

### 4.1. Database Changes
- **Migración requerida**: `No` (`migration_required: false`). Todas las tablas, FKs, restricciones de unicidad e índices necesarios (`users`, `courses`, `course_teachers`, `course_enrollments`, `curriculum_profiles`, `curriculum_units`, `curriculum_items`, `weekly_class_logs`, `weekly_log_items`) fueron creados en la migración `003`.

### 4.2. Core Security & Exception Additions
1. **`backend/app/core/config.py`**:
   - `JWT_SECRET_KEY: str = "dev-insecure-jwt-secret-change-in-production"`
   - `JWT_ALGORITHM: str = "HS256"`
   - `JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30`
2. **`backend/app/core/exceptions.py`**:
   - Soportar `headers: dict[str, str] | None = None` en `AppException` y propagarlo en `app_exception_handler`.
   - Añadir `BadRequestError` (`400`), `AuthenticationError` (`401`, con `WWW-Authenticate: Bearer`), `AuthorizationError` (`403`) y `ConflictError` (`409`).
3. **`backend/app/core/security.py`**:
   - `TokenPayload` (Pydantic model: `sub: uuid.UUID`, `role: UserRole`, `type: Literal["access"]`, `iat: int`, `exp: int`).
   - `create_access_token(user_id: uuid.UUID, role: UserRole, expires_delta: timedelta | None = None) -> str`.
   - `decode_access_token(token: str) -> TokenPayload` (lanza `AuthenticationError` ante firma inválida, expiración, algoritmo no coincidente o claims malformados).
   - `get_current_user(...) -> User`: valida `Authorization: Bearer <token>`, decodifica token, busca `User` en BD y exige `user.is_active is True`; ante cualquier fallo retorna `401 Unauthorized`.
   - `require_role(*allowed_roles: UserRole)`: factoría de dependencia FastAPI que exige `current_user.role in allowed_roles` o retorna `403 Forbidden`.

### 4.3. API & Data Contracts (`backend/app/homework/routers.py` y `schemas.py`)

Todos los endpoints siguientes requieren autenticación Bearer (`401` si falta/inválido/expirado/inactivo) y rol `ADMIN` o `TEACHER` (`403` para `STUDENT`). Los endpoints con `course_id` o `log_id` validan además titularidad docente vía `course_teachers` (`ADMIN` tiene acceso global; `TEACHER` no asignado recibe `403`).

| Método | Ruta | Código | Request Schema | Response Schema |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v1/homework/curriculum/profiles` | `200` | — | `list[CurriculumProfileSummarySchema]` |
| `GET` | `/api/v1/homework/curriculum/profiles/{profile_id}/tree` | `200` | Query `course_id: UUID \| None` | `CurriculumProfileTreeSchema` |
| `GET` | `/api/v1/homework/courses/{course_id}/roster` | `200` | — | `CourseRosterResponse` |
| `PATCH` | `/api/v1/homework/courses/{course_id}/enrollments/{student_id}/band` | `200` | `LearningBandUpdateRequest` | `CourseEnrollmentTeacherSchema` |
| `POST` | `/api/v1/homework/weekly-logs` | `201` | `WeeklyClassLogCreateRequest` | `WeeklyClassLogSchema` |
| `GET` | `/api/v1/homework/weekly-logs` | `200` | Query `course_id: UUID` | `list[WeeklyClassLogSchema]` |
| `GET` | `/api/v1/homework/weekly-logs/{log_id}` | `200` | — | `WeeklyClassLogSchema` |
| `PATCH` | `/api/v1/homework/weekly-logs/{log_id}` | `200` | `WeeklyClassLogUpdateRequest` | `WeeklyClassLogSchema` |
| `POST` | `/api/v1/homework/weekly-logs/{log_id}/publish` | `200` | — | `WeeklyClassLogPublishResponse` |

#### Esquemas Pydantic v2 clave (`backend/app/homework/schemas.py`):
- `CurriculumProfileSummarySchema`: metadatos del perfil sin árbol anidado.
- `ItemCoveredWeekSchema`: `weekly_log_id: uuid.UUID`, `week_start_date: date`, `status: WeeklyLogStatus`.
- `CurriculumItemTreeSchema(CurriculumItemSchema)`: añade `covered_weeks: list[ItemCoveredWeekSchema] = []`.
- `CurriculumUnitTreeSchema`: igual que `CurriculumUnitSchema` con `items: list[CurriculumItemTreeSchema]`.
- `CurriculumProfileTreeSchema(CurriculumProfileSummarySchema)`: añade `units: list[CurriculumUnitTreeSchema]`.
- `CourseRosterStudentSchema`: `enrollment_id`, `course_id`, `student_id`, `first_name`, `full_name`, `status`, `learning_band`, `updated_at` (sin `email`, `birth_date`, `password_hash` ni datos superfluos).
- `CourseRosterResponse`: `course_id`, `course_code`, `course_name`, `curriculum_profile_id`, `students: list[CourseRosterStudentSchema]`.
- `LearningBandUpdateRequest`: `learning_band: LearningBand`.
- `WeeklyClassLogCreateRequest`: `course_id: uuid.UUID`, `week_start_date: date`, `curriculum_item_ids: list[uuid.UUID] = []`, `teacher_notes: str | None = Field(default=None, max_length=2000)`.
- `WeeklyClassLogUpdateRequest`: `curriculum_item_ids: list[uuid.UUID] | None = None`, `teacher_notes: str | None = Field(default=None, max_length=2000)`.
- `WeeklyClassLogPublishResponse(WeeklyClassLogSchema)`: añade `generation_hook_dispatched: bool = False` (preparado para Celery en `HW-BE-03`).

### 4.4. Business Logic & Service Layer (`backend/app/homework/repositories.py` y `services.py`)
1. **Repositorios**:
   - `CurriculumRepository`:
     - `list_profiles(db)`
     - `get_profile_by_id(db, profile_id)` (unidades ordenadas por `term, sort_order` e ítems por `sort_order`)
     - `get_items_by_ids(db, item_ids)` (con `unit` cargado para validar pertenencia al `curriculum_profile_id` del curso)
   - `CourseHomeworkRepository`:
     - `get_course_by_id(db, course_id)`
     - `is_teacher_assigned(db, course_id, teacher_id) -> bool`
     - `list_course_roster(db, course_id)` (join `CourseEnrollment` + `User`, ordenado por `User.full_name`)
     - `get_enrollment(db, course_id, student_id)`
   - `WeeklyClassLogRepository`:
     - `get_by_id(db, log_id)`
     - `get_by_course_and_week(db, course_id, week_start_date)`
     - `list_by_course(db, course_id)` (ordenado por `week_start_date DESC`)
     - `get_item_coverage_for_course(db, course_id)` (mapeo `curriculum_item_id -> list[ItemCoveredWeekSchema]` ordenado cronológicamente)
     - `create_log(...)`, `replace_log_items(db, log, item_ids)`
2. **Servicios y Reglas de Negocio**:
   - **Titularidad docente (`_assert_course_access`)**:
     - Si el curso no existe → `NotFoundError` (`404`).
     - Si `current_user.role == UserRole.TEACHER` y no existe fila en `course_teachers` → `AuthorizationError` (`403`).
     - Si `current_user.role == UserRole.ADMIN` → permitido.
   - **Árbol curricular con semanas previas**:
     - Si `course_id` es proporcionado, valida acceso al curso (`404`/`403`) y anota `covered_weeks` en cada ítem.
   - **Creación de `WeeklyClassLog`**:
     - Deduplica `curriculum_item_ids` preservando el orden; verifica que todos existan (`404` si alguno no existe) y que pertenezcan a `course.curriculum_profile_id` si el curso tiene perfil asignado (`400` si no coincide).
     - Si ya existe log para `(course_id, week_start_date)` → `ConflictError` (`409`, `WEEKLY_LOG_ALREADY_EXISTS`).
     - `teacher_id = current_user.id`, `status = WeeklyLogStatus.DRAFT`, `published_at = None`.
   - **Actualización controlada (`PATCH /weekly-logs/{log_id}`)**:
     - Utiliza `model_fields_set` para distinguir campos omitidos vs `None`.
     - En `draft`: permite actualizar notas e ítems (incluso lista vacía).
     - En `published`: permite actualizar `teacher_notes` y reemplazar ítems solo si la nueva lista tiene $\ge 1$ ítem; intentar dejar un log publicado con 0 ítems lanza `ConflictError` (`409`, `PUBLISHED_LOG_REQUIRES_ITEMS`).
   - **Publicación (`POST /weekly-logs/{log_id}/publish`)**:
     - Si `log.status == WeeklyLogStatus.PUBLISHED` → `ConflictError` (`409`, `WEEKLY_LOG_ALREADY_PUBLISHED`).
     - Si `len(log.curriculum_item_ids) == 0` → `ConflictError` (`409`, `WEEKLY_LOG_EMPTY_ITEMS`).
     - Cambia a `published`, asigna `published_at = datetime.now(UTC)`, persiste y ejecuta el hook `on_weekly_log_published(weekly_log_id, course_id, item_count)` (stub desacoplado que registra un log estructurado sin PII y retorna `False` hasta conectar Celery en `HW-BE-03`).

---

## 5. Security, Privacy & Compliance
- **Autenticación y RBAC**: Todos los endpoints de `HW-BE-02` exigen token Bearer JWT válido (`401`) y rol `ADMIN` o `TEACHER` (`403` para `STUDENT`), más verificación de titularidad en `course_teachers` para `TEACHER` (`403` si intenta acceder a un curso ajeno).
- **Privacidad de `learning_band`**:
  - Solo expuesto en `GET /courses/{course_id}/roster` y `PATCH /courses/{course_id}/enrollments/{student_id}/band`, ambos blindados para `ADMIN` y `TEACHER` asignado.
  - `CourseEnrollmentPublicSchema` nunca incluye `learning_band`.
  - Ninguna respuesta de error ni ningún log contiene `learning_band` ni PII del menor (solo UUIDs y contadores).
- **Cero PII en logs y tokens**:
  - `TokenPayload` solo contiene `sub` (UUID), `role`, `type`, `iat`, `exp`.
  - Los logs estructurados del hook de publicación solo registran `weekly_log_id`, `course_id` e `item_count`.
- **Aislamiento modular**: cero modificaciones en tablas o endpoints del módulo de Writing (`rubrics`, `consumption`, `health`).

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Consulta del catálogo curricular y semanas previas cubiertas
- **Given**: Perfil `GET_3` sembrado en BD, un curso `GET3-MON` asignado a la profesora Sophie con un `WeeklyClassLog` previo en `2026-09-14` marcando 2 ítems.
- **When**: Sophie consulta `GET /api/v1/homework/curriculum/profiles` y `GET /api/v1/homework/curriculum/profiles/{profile_id}/tree?course_id={course_id}`.
- **Then**: Recibe `200 OK` con el perfil `GET_3`, el árbol completo ordenado (`term`, `sort_order`) y los 2 ítems anotados con `covered_weeks` conteniendo `2026-09-14`.

### Scenario 2: Gestión privada de bandas y roster del curso
- **Given**: Un curso asignado a Sophie con 2 alumnos matriculados (banda inicial `core`).
- **When**: Sophie consulta `GET /api/v1/homework/courses/{course_id}/roster` y actualiza un alumno a `support` vía `PATCH /api/v1/homework/courses/{course_id}/enrollments/{student_id}/band`.
- **Then**: Recibe `200 OK`, la banda se persiste en BD y el roster refleja `learning_band: "support"`; `CourseEnrollmentPublicSchema` nunca expone `learning_band`.

### Scenario 3: Ciclo completo del parte semanal y hook de publicación
- **Given**: Sophie autenticada para su curso `GET3-MON`.
- **When**: Crea un borrador vía `POST /api/v1/homework/weekly-logs`, consulta el historial (`GET /weekly-logs?course_id=...`) y el detalle (`GET /weekly-logs/{log_id}`), edita ítems y notas (`PATCH /weekly-logs/{log_id}`) y publica (`POST /weekly-logs/{log_id}/publish`).
- **Then**: El estado transiciona a `published`, se registra `published_at` en UTC y se dispara el hook `on_weekly_log_published` preparado para `HW-BE-03`.

### Scenario 4: Matriz de autorización y privacidad (`401` y `403`)
- **Given**: Usuarios `ADMIN`, `TEACHER` asignado, `TEACHER` no asignado, `STUDENT` y peticiones sin token / con token expirado o corrupto.
- **When**: Se invocan los 9 endpoints de `HW-BE-02`.
- **Then**:
  - Peticiones sin token, malformadas, expiradas o de usuario inactivo reciben `401 Unauthorized`.
  - `STUDENT` recibe `403 Forbidden` en todos los endpoints y `learning_band` nunca aparece en respuestas de error ni en `CourseEnrollmentPublicSchema`.
  - `TEACHER` no asignado recibe `403 Forbidden` en todos los endpoints ligados a `course_id` o `log_id` (incluyendo `?course_id=...` en `/tree`).
  - `ADMIN` y `TEACHER` asignado tienen acceso autorizado.

### Scenario 5: Manejo de conflictos y recursos inexistentes (`404` y `409`)
- **Given**: Un curso y un borrador semanal con 0 ítems y otro ya existente para `2026-09-14`.
- **When**: Se solicita un `profile_id`/`course_id`/`student_id`/`log_id` inexistente, se intenta crear un parte duplicado para la misma semana, se intenta publicar un borrador con 0 ítems o re-publicar un parte ya publicado.
- **Then**: Los recursos inexistentes devuelven `404 Not Found` y las violaciones de unicidad o publicación sin ítems devuelven `409 Conflict` con `StandardErrorResponse`.

---

## 7. Definition of Done Checklist
- [ ] `backend/app/core/security.py` implementado con JWT HS256, `get_current_user` y `require_role` (0 dependencias externas nuevas).
- [ ] Excepciones estándar (`400`, `401`, `403`, `409`) añadidas en `backend/app/core/exceptions.py`.
- [ ] Los 9 endpoints REST de `HW-BE-02` implementados en `backend/app/homework/routers.py` delegando en `services.py` y `repositories.py`.
- [ ] Esquemas Pydantic v2 estrictos en `backend/app/homework/schemas.py` sin fuga de `learning_band`.
- [ ] Hook `on_weekly_log_published` preparado y verificado para `HW-BE-03`.
- [ ] Tests unitarios e integración cubriendo happy paths, RBAC completo (`ADMIN`/`TEACHER` asignado/no asignado/`STUDENT`), privacidad de `learning_band` y códigos `401`/`403`/`404`/`409`/`422`.
- [ ] `pytest` 100% verde (0 regresiones en Writing), `ruff check .` y `mypy app tests` con 0 errores.
