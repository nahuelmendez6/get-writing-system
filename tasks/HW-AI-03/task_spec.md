# Task Specification: HW-AI-03 — Grafo de Resumen Semanal para Familias (`family_summary_graph`)

## 1. Metadata
- **Task ID**: `HW-AI-03`
- **Backlog Reference**: `HW-AI-03` (FASE 4 — TAREA 4.2 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `ai_service` (`ai_service/app/graphs/family_summary/`, `ai_service/app/schemas/homework.py`, `ai_service/app/api/v1/endpoints/homework.py`) + decoupled Pydantic contract mirror in `backend/app/homework/exercise_schemas.py`
- **Related Requirements**:
  - `HW-PRINCIPLE-1.2` (Desacoplamiento total vía HTTP interno con contratos Pydantic estrictos)
  - `HW-PRINCIPLE-1.5` (Privacidad de menores y bandas — solo primer nombre, cero apellidos/emails/bandas, ZDR obligatorio)
  - `HW-AI-03` (4 bloques estructurados en castellano, lectura móvil < 40 s, fidelidad estricta a los datos reales, trazabilidad `BE-14`)
- **Date**: `2026-12-08`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir el grafo LangGraph `family_summary_graph` (`PROMPT_VERSION = "fam_sum_v1.0"`) y su endpoint interno `POST /internal/homework/family-summary` para generar informes semanales breves, cálidos, en castellano sin jerga lingüística y 100% fieles a la actividad real del alumno (incluyendo casos extremos de 0 días practicados o 5/5 perfectos), con reporte de `token_usage` para `BE-14`.

---

## 3. Implementation Details

### 3.1. Anonymized Contracts (`FamilySummaryRequest` & `FamilySummaryOutput`)
- **`FamilySummaryRequest`** (`extra="forbid"`):
  - `student_first_name` (solo primer nombre; rechaza emails/patrones con `@`, máximo 40 caracteres)
  - `level_name`, `week_label`
  - `days_practiced` (`0..7`), `total_minutes` (`0..600`), `current_streak` (`>= 0`)
  - `topics_covered` (`list[str]`, min 1)
  - `friday_quiz_score` (`float | None`, `0.0..100.0`, nullable si no lo hizo)
  - `mastered_topics` (`list[str]`), `review_topics` (`list[str]`), `common_traps_hit` (`list[str]`)
  - `language: Literal["es"] = "es"`
- **`FamilySummaryOutput`** (`extra="forbid"`):
  - `what_we_worked_on`: resumen claro y sin jerga de lo visto esta semana.
  - `effort_and_consistency`: reconocimiento empático del hábito (o invitación amable sin culpa si practicó 0–1 días).
  - `strengths_and_next_steps`: qué domina ya y qué reforzaremos automáticamente la próxima semana.
  - `home_tip_2min`: micro-actividad concreta de 2 minutos en casa.
  - `model_used`, `prompt_version` (`"fam_sum_v1.0"`), `token_usage: HomeworkTokenUsage`.

### 3.2. LangGraph Pipeline (`ai_service/app/graphs/family_summary/`)
- 3-node compiled `StateGraph` with bounded retry loop (`MAX_RETRIES = 2`):
  1. `prepare_family_context`: sanitizes accidental hard PII (email/phone/ID/address) while preserving `student_first_name`, builds versioned prompt (`fam_sum_v1.0`).
  2. `generate_family_summary`: ZDR-enforced LLM invocation (`gemini`, `openai` with `store=False`, and high-quality Spanish `mock` generator handling 0 days, 1 day, partial week, and 5/5 perfect).
  3. `validate_family_summary`: enforces mobile reading cap (`<= 180` words total, `< 40s`), warm guilt-free Spanish tone, zero `learning_band` leakage, zero hard PII leakage, and strict factual fidelity (never fabricates Friday quiz score when `None`, never praises non-existent practice when `days_practiced == 0`).

### 3.3. Internal Endpoint
- `POST /internal/homework/family-summary` protected by `verify_internal_api_key` (`X-Internal-API-Key` / `Authorization: Bearer`).
