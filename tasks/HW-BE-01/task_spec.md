# Task Specification: HW-BE-01 — Modelado Curricular, Bandas Privadas y Registro Semanal

## 1. Metadata
- **Task ID**: `HW-BE-01`
- **Backlog Reference**: `HW-BE-01` (FASE 1 — TAREA 1.1 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/` + modelos académicos base en `backend/app/models/academic.py`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/` sin alterar Writing)
  - `HW-PRINCIPLE-1.5` (Privacidad estricta de `learning_band` y menores)
  - `HW-PRINCIPLE-1.6` (Transparencia docente y persistencia auditable)
  - `HW-BE-01` (Base curricular multi-nivel, bandas privadas y `WeeklyClassLog`)
- **Author**: Planner Agent
- **Date**: `2026-12-03`
- **Status**: `PLANNED` *(Approved by Human on 2026-12-03)*

---

## 2. Objective & Summary
Construir la capa de persistencia fundacional del módulo aislado **Agente 3: Deberes Inteligentes** (`backend/app/homework/`), habilitando:

1. **Aislamiento modular de Homework**: paquete `backend/app/homework/` con estructura limpia (`models.py`, `schemas.py`, `repositories.py`, `services.py`, `routers.py`, `seeds/`) y router registrado bajo `/api/v1/homework`.
2. **Catálogo curricular multi-nivel**: modelos SQLAlchemy 2.x (`CurriculumProfile`, `CurriculumUnit`, `CurriculumItem`) capaces de representar cualquier perfil de la academia (GET 1–6, Teens) con unidades de libro, Bridging y Phonics, trampas frecuentes (`common_traps`), reglas de andamiaje por banda (`scaffolding_rules`), ejemplos few-shot y reciclaje (`recycles_item_codes`).
3. **Modelos académicos compartidos (`User`, `Course`, `CourseTeacher`, `CourseEnrollment`)**: debido a que la Fase 3 de Writing (`BE-03`/`BE-05`) se encuentra pausada y esas tablas aún no existen en PostgreSQL, se crean los modelos compartidos canónicos alineados con `.agent-system/knowledge/ARCHITECTURE.md` en `backend/app/models/academic.py`, incorporando desde el origen `Course.curriculum_profile_id` (FK nullable) y `CourseEnrollment.learning_band` (`support | core | plus`, default `core`, `nullable=False`).
4. **Registro semanal docente**: `WeeklyClassLog` + tabla puente `WeeklyLogItem` (`weekly_log_items`) con restricción única `(course_id, week_start_date)` e integridad referencial real sobre `CurriculumItem`.
5. **Migración Alembic reversible y cobertura de tests**: migración `003_create_homework_curriculum_and_academic_tables.py` (revisando `002`) probada en `upgrade head` y `downgrade -1`, más tests unitarios de creación, relaciones, unicidad, integridad y rollback.

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Inspection
- **Disponible (`COMPLETED`)**:
  - `backend/app/core/models.py`: `Base`, `BaseModel` (UUID v4 PK + `created_at`/`updated_at` UTC), `TimestampMixin`, `UUIDPrimaryKeyMixin`.
  - `backend/app/core/database.py`: motor asíncrono `asyncpg` y dependencia `get_db_session`.
  - `backend/app/models/rubric.py` y `backend/app/models/consumption.py`: patrón validado `JSON().with_variant(JSONB(), "postgresql")` para compatibilidad simultánea con PostgreSQL en producción y SQLite in-memory en pytest.
  - `backend/alembic/versions/001_create_rubrics_and_criteria.py` y `002_create_token_usage_and_budget_tables.py`: cadena Alembic actual (`head = 002`).
  - `backend/app/api/v1/router.py`: punto central de registro de routers bajo `/api/v1`.
  - `backend/tests/conftest.py`: fixtures `db_session` (SQLite async in-memory) y `async_client`.
- **Gap detectado en `backend/alembic/env.py`**:
  - Actualmente `env.py` solo importa `app.models.rubric`. Debe importar también `app.models.consumption`, `app.models.academic` y `app.homework.models` para que `Base.metadata` refleje todos los modelos en autogeneración y comprobaciones.

### 3.2. Dependency Analysis — Missing `BE-05` (`User`, `Course`, `CourseEnrollment`)
- `HW-BE-01` declara como dependencias `BE-02` (completada en `TASK-1.1`) y `BE-05` (Cursos y Matrículas, perteneciente al track pausado de Writing).
- **Inspección verificada**: no existen aún tablas ni modelos ORM para `users`, `courses`, `course_teachers` ni `course_enrollments` en `backend/app/models/`.
- **Decisión arquitectónica propuesta (requiere confirmación humana)**:
  - Introducir `backend/app/models/academic.py` con los modelos compartidos mínimos y canónicos definidos en `ARCHITECTURE.md` (`User`, `Course`, `CourseTeacher`, `CourseEnrollment`), de modo que:
    - `Course.curriculum_profile_id` sea FK nullable hacia `curriculum_profiles.id` (`ondelete="SET NULL"`).
    - `CourseEnrollment.learning_band` sea obligatorio con valor por defecto `core`.
    - `WeeklyClassLog.course_id` y `WeeklyClassLog.teacher_id` tengan claves foráneas reales a `courses.id` y `users.id`.
    - Cuando se retome la Fase 3 de Writing (`TASK-3.1`/`TASK-3.2`/`TASK-3.3`), las tablas `users`, `courses`, `course_teachers` y `course_enrollments` ya existirán con el contrato esperado y sin migraciones destructivas.
    - No se altera ninguna tabla ni endpoint existente de Writing (`rubrics`, `rubric_criteria`, `token_*`).

### 3.3. Reusable Assets
- `BaseModel` (`backend/app/core/models.py`)
- `JSON().with_variant(JSONB(), "postgresql")` y `PG_UUID(as_uuid=True)`
- `get_db_session` (`backend/app/core/database.py`)

---

## 4. Implementation Details

### 4.1. Package Structure (`backend/app/homework/`)
Crear la estructura aislada:
```text
backend/app/
├── models/
│   ├── __init__.py          # Re-exportar User, Course, CourseTeacher, CourseEnrollment
│   └── academic.py          # Modelos compartidos mínimos (User, Course, CourseTeacher, CourseEnrollment)
└── homework/
    ├── __init__.py
    ├── models.py            # Enums + CurriculumProfile, CurriculumUnit, CurriculumItem, WeeklyClassLog, WeeklyLogItem
    ├── schemas.py           # Pydantic v2 base schemas (internos / docentes; sin exponer learning_band a alumnos)
    ├── repositories.py      # Abstracciones CRUD base de currículo y weekly logs
    ├── services.py          # Capa de servicio inicial (validación de dominio y orquestación)
    ├── routers.py           # APIRouter montado en /api/v1/homework (con GET /health del módulo)
    └── seeds/
        └── __init__.py      # Preparado para HW-DATA-01
```

Registrar en `backend/app/api/v1/router.py`:
```python
from app.homework.routers import router as homework_router
api_router.include_router(homework_router, prefix="/homework", tags=["Homework"])
```

### 4.2. Database Changes & SQLAlchemy 2.0 Models

> **Convención de compatibilidad PostgreSQL / SQLite**:
> - Todos los modelos heredan de `BaseModel` (`id: UUID`, `created_at: DateTime(timezone=True)`, `updated_at: DateTime(timezone=True)`).
> - Campos JSONB usan `JSON().with_variant(JSONB(), "postgresql")`.
> - Enums usan `StrEnum` en Python + `sa.Enum(..., native_enum=False, values_callable=...)` con `CheckConstraint` explícitos en BD para garantizar validación estricta en PostgreSQL y SQLite y evitar tipos ENUM huérfanos en `downgrade`.

#### A. Modelos Compartidos (`backend/app/models/academic.py`)

1. **Enums**:
   - `UserRole(StrEnum)`: `admin`, `teacher`, `student`
   - `EnrollmentStatus(StrEnum)`: `active`, `inactive`, `completed`
   - `LearningBand(StrEnum)`: `support`, `core`, `plus`

2. **`User` (`__tablename__ = "users"`)**:
   - `email: Mapped[str]` — `String(255)`, `unique=True`, `nullable=False`, `index=True`
   - `first_name: Mapped[str]` — `String(100)`, `nullable=False` (permite personalización segura sin enviar apellidos a `ai_service`)
   - `full_name: Mapped[str]` — `String(200)`, `nullable=False`
   - `password_hash: Mapped[str]` — `String(255)`, `nullable=False`
   - `role: Mapped[UserRole]` — `Enum(UserRole, native_enum=False, length=20)`, `nullable=False`, `index=True`
   - `is_active: Mapped[bool]` — `Boolean`, `default=True`, `nullable=False`
   - `birth_date: Mapped[date | None]` — `Date`, `nullable=True` (soporte RGPD menores en `HW-SEC-01`)
   - `guardian_consent_json: Mapped[dict[str, Any] | None]` — `JSON().with_variant(JSONB(), "postgresql")`, `nullable=True`

3. **`Course` (`__tablename__ = "courses"`)**:
   - `code: Mapped[str]` — `String(50)`, `unique=True`, `nullable=False`, `index=True`
   - `name: Mapped[str]` — `String(150)`, `nullable=False`
   - `level: Mapped[str]` — `String(20)`, `nullable=False`, `index=True`
   - `academic_period: Mapped[str]` — `String(50)`, `nullable=False`, `default="2026-2027"`
   - `is_active: Mapped[bool]` — `Boolean`, `default=True`, `nullable=False`
   - `curriculum_profile_id: Mapped[uuid.UUID | None]` — `PG_UUID(as_uuid=True)`, `ForeignKey("curriculum_profiles.id", ondelete="SET NULL")`, `nullable=True`, `index=True`
   - Relaciones: `curriculum_profile`, `teachers` (`CourseTeacher`), `enrollments` (`CourseEnrollment`).

4. **`CourseTeacher` (`__tablename__ = "course_teachers"`)**:
   - `course_id: Mapped[uuid.UUID]` — `ForeignKey("courses.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `teacher_id: Mapped[uuid.UUID]` — `ForeignKey("users.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `UniqueConstraint("course_id", "teacher_id", name="uq_course_teachers_course_teacher")`

5. **`CourseEnrollment` (`__tablename__ = "course_enrollments"`)**:
   - `course_id: Mapped[uuid.UUID]` — `ForeignKey("courses.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `student_id: Mapped[uuid.UUID]` — `ForeignKey("users.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `status: Mapped[EnrollmentStatus]` — `Enum(EnrollmentStatus, native_enum=False, length=20)`, `default=EnrollmentStatus.ACTIVE`, `nullable=False`, `index=True`
   - `learning_band: Mapped[LearningBand]` — `Enum(LearningBand, native_enum=False, length=20)`, `default=LearningBand.CORE`, `server_default="core"`, `nullable=False`
   - `UniqueConstraint("course_id", "student_id", name="uq_course_enrollments_course_student")`
   - Índice compuesto: `ix_course_enrollments_course_status (course_id, status)`.

#### B. Modelos de Homework (`backend/app/homework/models.py`)

1. **Enums**:
   - `UnitType(StrEnum)`: `book`, `bridging`, `phonics`
   - `CurriculumItemType(StrEnum)`: `vocabulary`, `grammar`, `phonics`, `bridging`, `reading_writing`, `listening`
   - `WeeklyLogStatus(StrEnum)`: `draft`, `published`

2. **`CurriculumProfile` (`__tablename__ = "curriculum_profiles"`)**:
   - `code: Mapped[str]` — `String(50)`, `unique=True`, `nullable=False`, `index=True` (ej. `GET_3`)
   - `name: Mapped[str]` — `String(150)`, `nullable=False`
   - `age_min: Mapped[int]` — `Integer`, `nullable=False`
   - `age_max: Mapped[int]` — `Integer`, `nullable=False`
   - `cefr_level: Mapped[str]` — `String(20)`, `nullable=False`, `index=True`
   - `session_minutes_target: Mapped[int]` — `Integer`, `nullable=False`, `default=10`
   - `exercises_per_daily_pack: Mapped[int]` — `Integer`, `nullable=False`, `default=7`
   - `exercises_per_friday_quiz: Mapped[int]` — `Integer`, `nullable=False`, `default=10`
   - `allowed_archetypes: Mapped[list[str]]` — `JSON/JSONB`, `default=list`, `nullable=False`
   - `band_defaults: Mapped[dict[str, Any]]` — `JSON/JSONB`, `default=dict`, `nullable=False`
   - `tone_guidelines: Mapped[str]` — `Text`, `default=""`, `nullable=False`
   - `CheckConstraint("age_min >= 3 AND age_max >= age_min", name="ck_curriculum_profiles_age_range")`
   - `CheckConstraint("session_minutes_target > 0", name="ck_curriculum_profiles_session_minutes")`
   - Relación `units: Mapped[list[CurriculumUnit]]` (`cascade="all, delete-orphan"`, `order_by="CurriculumUnit.term, CurriculumUnit.sort_order"`).

3. **`CurriculumUnit` (`__tablename__ = "curriculum_units"`)**:
   - `profile_id: Mapped[uuid.UUID]` — `ForeignKey("curriculum_profiles.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `code: Mapped[str]` — `String(50)`, `unique=True`, `nullable=False`, `index=True`
   - `title: Mapped[str]` — `String(200)`, `nullable=False`
   - `unit_type: Mapped[UnitType]` — `Enum(UnitType, native_enum=False, length=20)`, `nullable=False`, `index=True`
   - `term: Mapped[int]` — `Integer`, `nullable=False` (`CheckConstraint("term >= 1 AND term <= 3", name="ck_curriculum_units_term_range")`)
   - `sort_order: Mapped[int]` — `Integer`, `default=0`, `nullable=False`
   - `paired_unit_code: Mapped[str | None]` — `String(50)`, `nullable=True`
   - Índice compuesto: `ix_curriculum_units_profile_term_order (profile_id, term, sort_order)`.
   - Relaciones: `profile`, `items: Mapped[list[CurriculumItem]]` (`cascade="all, delete-orphan"`, `order_by="CurriculumItem.sort_order"`).

4. **`CurriculumItem` (`__tablename__ = "curriculum_items"`)**:
   - `unit_id: Mapped[uuid.UUID]` — `ForeignKey("curriculum_units.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `code: Mapped[str]` — `String(80)`, `unique=True`, `nullable=False`, `index=True`
   - `title: Mapped[str]` — `String(250)`, `nullable=False`
   - `item_type: Mapped[CurriculumItemType]` — `Enum(CurriculumItemType, native_enum=False, length=30)`, `nullable=False`, `index=True`
   - `target_content: Mapped[dict[str, Any]]` — `JSON/JSONB`, `default=dict`, `nullable=False`
   - `common_traps: Mapped[list[Any]]` — `JSON/JSONB`, `default=list`, `nullable=False`
   - `scaffolding_rules: Mapped[dict[str, Any]]` — `JSON/JSONB`, `default=dict`, `nullable=False`
   - `few_shot_examples: Mapped[list[Any]]` — `JSON/JSONB`, `default=list`, `nullable=False`
   - `recycles_item_codes: Mapped[list[str]]` — `JSON/JSONB`, `default=list`, `nullable=False`
   - `sort_order: Mapped[int]` — `Integer`, `default=0`, `nullable=False`
   - `version: Mapped[int]` — `Integer`, `default=1`, `nullable=False` (`CheckConstraint("version >= 1", name="ck_curriculum_items_version_positive")`)
   - Índice compuesto: `ix_curriculum_items_unit_order (unit_id, sort_order)`.
   - Relación: `unit`.

5. **`WeeklyClassLog` (`__tablename__ = "weekly_class_logs"`)**:
   - `course_id: Mapped[uuid.UUID]` — `ForeignKey("courses.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `teacher_id: Mapped[uuid.UUID]` — `ForeignKey("users.id", ondelete="RESTRICT")`, `nullable=False`, `index=True`
   - `week_start_date: Mapped[date]` — `Date`, `nullable=False`, `index=True`
   - `teacher_notes: Mapped[str | None]` — `Text`, `nullable=True`
   - `status: Mapped[WeeklyLogStatus]` — `Enum(WeeklyLogStatus, native_enum=False, length=20)`, `default=WeeklyLogStatus.DRAFT`, `nullable=False`, `index=True`
   - `published_at: Mapped[datetime | None]` — `DateTime(timezone=True)`, `nullable=True`
   - Restricción única: `UniqueConstraint("course_id", "week_start_date", name="uq_weekly_class_logs_course_week")`.
   - Índice compuesto: `ix_weekly_class_logs_course_status (course_id, status)`.
   - Relación `log_items: Mapped[list[WeeklyLogItem]]` (`cascade="all, delete-orphan"`, `lazy="selectin"`) + propiedad auxiliar `curriculum_item_ids: list[uuid.UUID]`.

6. **`WeeklyLogItem` (`__tablename__ = "weekly_log_items"`)**:
   - Tabla puente normalizada (garantiza FK real hacia `curriculum_items.id` con `ondelete="RESTRICT"` para que re-ejecuciones de seeds o cambios nunca rompan partes históricos, y acelera la consulta de semanas previas en `HW-BE-02`).
   - `weekly_log_id: Mapped[uuid.UUID]` — `ForeignKey("weekly_class_logs.id", ondelete="CASCADE")`, `nullable=False`, `index=True`
   - `curriculum_item_id: Mapped[uuid.UUID]` — `ForeignKey("curriculum_items.id", ondelete="RESTRICT")`, `nullable=False`, `index=True`
   - Restricción única: `UniqueConstraint("weekly_log_id", "curriculum_item_id", name="uq_weekly_log_items_log_item")`.

#### C. Migración Alembic (`003_create_homework_curriculum_and_academic_tables.py`)
- `revision = "003"`, `down_revision = "002"`.
- Orden de creación en `upgrade()` respetando dependencias de FK:
  1. `users`
  2. `curriculum_profiles`
  3. `curriculum_units`
  4. `curriculum_items`
  5. `courses` (con `curriculum_profile_id` nullable FK -> `curriculum_profiles.id`)
  6. `course_teachers`
  7. `course_enrollments` (con `learning_band` default `'core'` NOT NULL)
  8. `weekly_class_logs`
  9. `weekly_log_items`
- `downgrade()` elimina índices y tablas exactamente en orden inverso (`weekly_log_items` → `weekly_class_logs` → `course_enrollments` → `course_teachers` → `courses` → `curriculum_items` → `curriculum_units` → `curriculum_profiles` → `users`), dejando las tablas de Writing (`rubrics`, `rubric_criteria`, `token_*`) completamente intactas.

### 4.3. API & Data Contracts
- En `HW-BE-01` el foco son los modelos, migraciones, repositorios base y registro del router `/api/v1/homework`. Los endpoints REST completos de catálogo, bandas y partes semanales corresponden a `HW-BE-02`.
- Se registra únicamente `GET /api/v1/homework/health` (`200 OK`) retornando `HomeworkModuleHealthResponse` para verificar el montaje del router en la aplicación FastAPI sin introducir endpoints especulativos.
- En `backend/app/homework/schemas.py` se definen los contratos Pydantic v2 base (`ConfigDict(from_attributes=True)`) alineados con los modelos:
  - `HomeworkModuleHealthResponse`
  - `CurriculumProfileSchema`
  - `CurriculumUnitSchema`
  - `CurriculumItemSchema`
  - `WeeklyClassLogSchema`
  - `CourseEnrollmentPublicSchema` (explicitly **WITHOUT** `learning_band`) vs `CourseEnrollmentTeacherSchema` (includes `learning_band`, exclusively for `ADMIN`/`TEACHER`).

### 4.4. Business Logic & Repository Layer
- `backend/app/homework/repositories.py`:
  - `CurriculumRepository`: consultas base por `code`/`id` y carga ordenada de árbol `Profile -> Units -> Items`.
  - `WeeklyClassLogRepository`: creación/obtención de partes por `(course_id, week_start_date)` y asociación de `WeeklyLogItem`.
- `backend/app/homework/services.py`:
  - `HomeworkCurriculumService` (base extensible para `HW-BE-02` y `HW-DATA-01`).

---

## 5. Security, Privacy & Compliance
- **Privacidad de `learning_band`**: el campo existe en `CourseEnrollment` con valor por defecto `core`, pero se separan estrictamente los esquemas Pydantic (`CourseEnrollmentPublicSchema` nunca incluye `learning_band`).
- **RGPD y menores**: `User` separa `first_name` de `full_name` y prepara `birth_date` / `guardian_consent_json` sin exponer PII en claves ni URLs; nunca se utiliza el DNI como contraseña (`password_hash` con hash seguro).
- **Integridad de datos**: `CheckConstraint` en rangos de edad, trimestre (`1..3`), versión (`>= 1`) y enums; `UniqueConstraint` en códigos curriculares y `(course_id, week_start_date)`.
- **Aislamiento**: cero importaciones de `ai_service` o LangGraph en `backend/app/homework/`.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Almacenamiento de múltiples perfiles curriculares multi-nivel
- **Given**: Una base de datos con el esquema migrado a `003`.
- **When**: Se crean perfiles `GET_3` y `GET_1` con unidades de tipo `book`, `bridging` y `phonics` e ítems con `target_content`, `common_traps`, `scaffolding_rules`, `few_shot_examples` y `recycles_item_codes`.
- **Then**: Todas las entidades se persisten con UUID v4, timestamps UTC y relaciones navegables ordenadas por `term` y `sort_order`.

### Scenario 2: Banda de aprendizaje privada con valor por defecto `core`
- **Given**: Un curso vinculado a un `CurriculumProfile` (y otro curso de Writing con `curriculum_profile_id=None`) y un estudiante matriculado en `CourseEnrollment` sin especificar `learning_band`.
- **When**: Se persiste la matrícula en base de datos y se serializa con `CourseEnrollmentPublicSchema` vs `CourseEnrollmentTeacherSchema`.
- **Then**: `CourseEnrollment.learning_band` toma automáticamente el valor `LearningBand.CORE`, el curso de Writing funciona con `curriculum_profile_id=None`, y `CourseEnrollmentPublicSchema` no expone `learning_band`.

### Scenario 3: Unicidad semanal `(course_id, week_start_date)` e integridad en `WeeklyClassLog`
- **Given**: Un `WeeklyClassLog` existente para un curso y el lunes `2026-10-05` con 2 `CurriculumItem` asociados en `weekly_log_items`.
- **When**: Se intenta insertar un segundo `WeeklyClassLog` para el mismo `(course_id, week_start_date)` o asociar dos veces el mismo `curriculum_item_id` al mismo parte.
- **Then**: La base de datos lanza `IntegrityError` y la sesión permite rollback limpio sin corromper registros previos.

### Scenario 4: Migración Alembic reversible (`upgrade head` y `downgrade -1`) sin impacto en Writing
- **Given**: Una instancia PostgreSQL con las migraciones `001` y `002` aplicadas y datos de `rubrics` / `token_usage_records`.
- **When**: Se ejecuta `alembic upgrade head` (aplicando `003`) y posteriormente `alembic downgrade -1` (volviendo a `002`) y de nuevo `alembic upgrade head`.
- **Then**: Ambas operaciones terminan sin errores y las tablas de Writing (`rubrics`, `rubric_criteria`, `token_usage_records`, `token_budget_configs`, `token_alert_logs`) permanecen intactas.

### Scenario 5: Registro aislado del router `/api/v1/homework`
- **Given**: La aplicación FastAPI inicializada (`app.main.app`).
- **When**: Se consulta `GET /api/v1/homework/health` y el endpoint existente `GET /api/v1/rubrics`.
- **Then**: `/api/v1/homework/health` responde `200 OK` confirmando el montaje del módulo y todos los tests previos de Writing/Consumption continúan en verde sin regresiones.

---

## 7. Definition of Done Checklist
- [ ] Paquete `backend/app/homework/` creado con `models.py`, `schemas.py`, `repositories.py`, `services.py`, `routers.py` y `seeds/`.
- [ ] Modelos compartidos `User`, `Course`, `CourseTeacher`, `CourseEnrollment` implementados en `backend/app/models/academic.py` y exportados en `backend/app/models/__init__.py` y `backend/alembic/env.py`.
- [ ] Router `/api/v1/homework` registrado en `backend/app/api/v1/router.py`.
- [ ] Migración Alembic `003` implementada y verificada (`upgrade head` y `downgrade -1`).
- [ ] Tests unitarios e integración de `HW-BE-01` pasando en `pytest` + 0 regresiones en suites existentes.
- [ ] `ruff check .` y `mypy --strict` pasando con 0 errores.
- [ ] Cero filtración de `learning_band` en esquemas públicos y cero alteración del módulo de Writing.
