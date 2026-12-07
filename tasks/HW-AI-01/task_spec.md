# Task Specification: HW-AI-01 — Contratos Pydantic de Arquetipos Cerrados

## 1. Metadata
- **Task ID**: `HW-AI-01`
- **Backlog Reference**: `HW-AI-01` (FASE 2 — TAREA 2.1 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `fullstack` (`ai_service/app/schemas/homework.py`, `backend/app/homework/schemas.py`, `frontend/src/features/homework/types/exercises.ts`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular sin alterar el módulo de Writing)
  - `HW-PRINCIPLE-1.2` (Desacoplamiento total: `backend` jamás importa código de `ai_service`)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores: únicamente los 7 arquetipos cerrados en `ExerciseUnion`)
  - `HW-PRINCIPLE-1.5` (Cero PII en `HomeworkGenerationRequest` y contratos IA)
  - `HW-AI-01` (Contratos Pydantic estrictos y tipos TypeScript sincronizados)
- **Author**: Planner Agent
- **Date**: `2026-12-07`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Definir los contratos de datos estrictos de entrada y salida para el motor generador de deberes (**HW FASE 2 — IA First**) y replicarlos con fidelidad 1:1 en los tres subsistemas desacoplados (`ai_service`, `backend`, `frontend`):

1. **`BaseExercise` + unión discriminada `ExerciseUnion`** con los **7 arquetipos cerrados** (`multiple_choice`, `dialogue_response`, `fill_blank_bank`, `word_unscramble`, `bucket_sort`, `short_text_cloze`, `phonics_sound_match`) y `ConfigDict(extra="forbid")`, impidiendo cualquier campo no previsto o chat libre.
2. **Validadores `@model_validator` estrictos** para rechazar automáticamente salidas LLM malformadas, incoherentes o fuera de rango antes de salir de `ai_service` (índices fuera de rango, opciones duplicadas o vacías, huecos `[i]` inconsistentes en `ShortTextCloze`, respuestas aceptadas fuera del banco cuando `allow_free_typing=False`, tokens desalineados en `WordUnscramble`, límites de 1–3 palabras en Movers Part 5, etc.).
3. **Contratos de generación y salida**: `HomeworkGenerationRequest` (perfil, `pack_type`, `difficulty_band`, `weekly_items`, `srs_review_items`, `teacher_notes`, `previous_prompts_to_avoid`, `exercise_count` — **cero PII del menor**) y `HomeworkPackOutput` (`pack_title`, `estimated_minutes`, `exercises`, `model_used`, `prompt_version`, `token_usage`).
4. **Réplica exacta y desacoplada**:
   - `ai_service/app/schemas/homework.py` (y re-exportado en `ai_service/app/schemas/__init__.py`)
   - `backend/app/homework/exercise_schemas.py` re-exportado en `backend/app/homework/schemas.py` (sin importar `ai_service`)
   - `frontend/src/features/homework/types/exercises.ts` (unión discriminada TypeScript estricta, 0 `any`).

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Alignment
- **`backend/app/homework/seeds/schema.py` (`HW-DATA-01`)**: ya define `AllowedArchetype` con los 7 arquetipos exactos.
- **`backend/app/homework/seeds/get3_curriculum.json` (`HW-DATA-01`)**: sus `few_shot_examples` utilizan consistentemente:
  - `short_text_cloze`: `text` (con marcadores `[1]..[n]`) y `gaps` (`gap_number`, `options`, `accepted_answers`, `max_words`).
  - `bucket_sort`: `bucket_a_label`, `bucket_b_label`, `items` (`text`, `correct_bucket: "A" | "B"`).
  - `word_unscramble`: `scrambled_tokens`, `accepted_sentences`.
  - `fill_blank_bank`: `sentence_template`, `word_bank`, `accepted_answers`, `allow_free_typing`.
  - `dialogue_response`: `speaker_name`, `speaker_line`, `options`, `correct_option_index`.
  - `multiple_choice`: `options`, `correct_option_index`.
- **`ai_service/app/schemas/`**: todos los esquemas de `ai_service` viven bajo `ai_service/app/schemas/` (`request.py`, `response.py`, `privacy.py`, `consumption.py`, `benchmark.py`). El nuevo archivo se ubica en `ai_service/app/schemas/homework.py`.

### 3.2. Pre-requisite Tasks
- `AI-01` (`TASK-1.2`, `COMPLETED`) y `HW-DATA-01` (`COMPLETED`).

---

## 4. Implementation Details

### 4.1. Closed-Archetype Exercise Schemas (`ExerciseUnion`)
Todos los modelos usan `ConfigDict(extra="forbid")` y discriminador `archetype`:

1. **`BaseExercise`**:
   - `exercise_id: str` (`min_length=1`, `max_length=64`)
   - `curriculum_item_code: str` (`min_length=3`, `max_length=80`)
   - `difficulty_band: Literal["support", "core", "plus"]`
   - `prompt: str` (`min_length=3`, `max_length=1500`)
   - `hint: str` (`min_length=3`, `max_length=300`)
   - `positive_feedback: str` (`min_length=2`, `max_length=300`)
   - `audio_text: str | None = None` (`max_length=500`)

2. **`MultipleChoiceExercise`** (`archetype: Literal["multiple_choice"]`):
   - `options: list[str]` (`min_length=2`, `max_length=4`), sin vacías ni duplicadas (normalizando espacios y mayúsculas/minúsculas).
   - `correct_option_index: int` (`0 <= index < len(options)`).

3. **`DialogueResponseExercise`** (`archetype: Literal["dialogue_response"]`):
   - `speaker_name: str` (`min_length=1`, `max_length=60`)
   - `speaker_line: str` (`min_length=2`, `max_length=400`)
   - `options: list[str]` (`min_length=2`, `max_length=3`), sin vacías ni duplicadas.
   - `correct_option_index: int` (`0 <= index < len(options)`).

4. **`FillBlankBankExercise`** (`archetype: Literal["fill_blank_bank"]`):
   - `sentence_template: str` (debe contener el hueco `___`).
   - `word_bank: list[str]` (`min_length=1`, entradas no vacías y únicas; si `allow_free_typing=False`, `len(word_bank) >= 2`).
   - `accepted_answers: list[str]` (`min_length=1`, no vacías y únicas).
   - `allow_free_typing: bool = False`.
   - Validador: cuando `allow_free_typing=False`, al menos una entrada de `accepted_answers` (normalizada) debe existir en `word_bank`.

5. **`WordUnscrambleExercise`** (`archetype: Literal["word_unscramble"]`):
   - `scrambled_tokens: list[str]` (`min_length=2`, tokens no vacíos).
   - `accepted_sentences: list[str]` (`min_length=1`, frases no vacías y únicas).
   - Validador: el multiconjunto de palabras normalizadas (minúsculas, sin puntuación final) de cada `accepted_sentence` debe coincidir exactamente con el multiconjunto de palabras de `scrambled_tokens`.

6. **`BucketSortExercise`** (`archetype: Literal["bucket_sort"]`):
   - `bucket_a_label: str`, `bucket_b_label: str` (no vacías y distintas entre sí tras normalizar).
   - `items: list[BucketSortItem]` (`min_length=3`, `max_length=6`), donde `BucketSortItem` tiene `text: str` (único, no vacío) y `correct_bucket: Literal["A", "B"]`.

7. **`ShortTextClozeExercise`** (`archetype: Literal["short_text_cloze"]`):
   - `text: str` (con marcadores `[1]..[n]`).
   - `gaps: list[ClozeGap]` (`min_length=1`), donde `ClozeGap` tiene `gap_number: int >= 1`, `options: list[str] | None = None`, `accepted_answers: list[str]` (`min_length=1`), `max_words: int = Field(default=3, ge=1, le=3)`.
   - Validadores:
     - Extrae `[(\d+)]` de `text`: sin marcadores duplicados, numeración exacta consecutiva `1..n` igual a `{g.gap_number for g in gaps}`.
     - Si `gap.options is not None` (Movers Part 4): `2 <= len(options) <= 4`, sin duplicados ni vacías, y todas las `accepted_answers` (normalizadas) deben pertenecer a `options`.
     - Si `gap.options is None` (Movers Part 5): toda `accepted_answer` debe tener entre `1` y `gap.max_words` ($\le 3$) palabras.

8. **`PhonicsSoundMatchExercise`** (`archetype: Literal["phonics_sound_match"]`):
   - `target_phoneme: str` (`min_length=1`, `max_length=40`)
   - `audio_asset_key: str` (`min_length=1`, `max_length=255`)
   - `options: list[str]` (`min_length=2`, `max_length=4`), sin duplicados ni vacías.
   - `correct_option_index: int` (`0 <= index < len(options)`).

### 4.2. Generation Request & Pack Output Contracts
- **`HomeworkProfileContext`**: `code`, `name`, `age_min`, `age_max` (`age_max >= age_min`), `cefr_level`, `session_minutes_target`, `allowed_archetypes: list[HomeworkArchetype]` (`min_length=1`, únicos), `band_defaults`, `tone_guidelines`.
- **`CurriculumItemPromptContext`**: `code`, `title`, `item_type`, `target_content`, `common_traps`, `scaffolding_rules`, `few_shot_examples`, `recycles_item_codes`.
- **`HomeworkGenerationRequest`**:
  - `profile: HomeworkProfileContext`
  - `pack_type: Literal["daily", "friday_quiz"]`
  - `difficulty_band: Literal["support", "core", "plus"]`
  - `weekly_items: list[CurriculumItemPromptContext]` (`min_length=1`, códigos únicos)
  - `srs_review_items: list[CurriculumItemPromptContext]` (códigos únicos)
  - `teacher_notes: str | None = Field(default=None, max_length=2000)`
  - `previous_prompts_to_avoid: list[str] = Field(default_factory=list)`
  - `exercise_count: int = Field(..., ge=1, le=15)`
- **`HomeworkTokenUsage`**: `input_tokens >= 0`, `output_tokens >= 0`, `total_tokens >= 0` (`total_tokens >= input_tokens + output_tokens`), `estimated_cost_eur >= 0.0`, `estimated_cost_usd >= 0.0`.
- **`HomeworkPackOutput`**:
  - `pack_title: str` (`min_length=2`, `max_length=200`)
  - `estimated_minutes: int` (`ge=1`, `le=30`)
  - `exercises: list[ExerciseUnion]` (`min_length=1`, `exercise_id` únicos en el pack)
  - `model_used: str` (`min_length=1`, `max_length=100`)
  - `prompt_version: str` (`min_length=1`, `max_length=50`)
  - `token_usage: HomeworkTokenUsage`

### 4.3. Cross-Stack Replication
1. **`ai_service/app/schemas/homework.py`** (+ re-export en `ai_service/app/schemas/__init__.py`).
2. **`backend/app/homework/exercise_schemas.py`** re-exportado desde **`backend/app/homework/schemas.py`** (cero imports desde `ai_service`).
3. **`frontend/src/features/homework/types/exercises.ts`** con `ExerciseUnion`, los 7 arquetipos, `HomeworkGenerationRequest`, `HomeworkPackOutput` y `HomeworkTokenUsage` (0 `any`).

---

## 5. Security, Privacy & Compliance
- **Cero chat libre**: `ExerciseUnion` solo acepta los 7 valores cerrados de `archetype`; cualquier arquetipo desconocido (ej. `"free_chat"`) o campo extra (`extra="forbid"`) es rechazado por Pydantic.
- **Cero PII en contratos IA**: `HomeworkGenerationRequest` no incluye campos de nombre, apellido, email ni UUID del estudiante (y `extra="forbid"` impide inyectarlos accidentalmente).
- **Aislamiento**: sin cambios en endpoints ni modelos de Writing; `backend` nunca importa `ai_service`.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Validación positiva de los 7 arquetipos y de todos los `few_shot_examples` de GET 3
- **Given**: Instancias válidas de los 7 arquetipos cerrados y el archivo `get3_curriculum.json`.
- **When**: Se validan con `ExerciseUnion` / `HomeworkPackOutput` tanto en `ai_service` como en `backend`.
- **Then**: Todas validan con éxito, la serialización JSON es idéntica entre `ai_service` y `backend`, y todos los `few_shot_examples` del dataset GET 3 son 100% compatibles con el contrato.

### Scenario 2: Rechazo automático de salidas malformadas o fuera de rango
- **Given**: Payloads defectuosos: `correct_option_index >= len(options)`, opciones duplicadas, `free_chat` como arquetipo, campos extra (PII inyectada en request), `ShortTextCloze` con marcador `[2]` faltante o respuesta de 4 palabras en Part 5, `FillBlankBank` sin `___` o sin respuesta en `word_bank`, `WordUnscramble` con palabra inventada, `BucketSort` con 2 ítems o etiquetas iguales, `HomeworkPackOutput` con `exercise_id` duplicado.
- **When**: Se validan con Pydantic.
- **Then**: Todos lanzan `ValidationError` descriptivo antes de salir de `ai_service`.

### Scenario 3: Sincronización de tipos TypeScript en `frontend`
- **Given**: `frontend/src/features/homework/types/exercises.ts` y tests unitarios de narrowing sobre `ExerciseUnion`.
- **When**: Se ejecuta `npm test` y `npm run build` (`tsc -b && vite build`).
- **Then**: Compilación estricta con 0 errores y 0 `any`.

---

## 7. Definition of Done Checklist
- [ ] `ai_service/app/schemas/homework.py` implementado con `BaseExercise`, `ExerciseUnion` (7 arquetipos), validadores `@model_validator` estrictos, `HomeworkGenerationRequest` y `HomeworkPackOutput`.
- [ ] Contratos replicados exactamente en `backend/app/homework/schemas.py` (vía `exercise_schemas.py` re-exportado) sin importar `ai_service`.
- [ ] Contratos replicados en `frontend/src/features/homework/types/exercises.ts` (0 `any`).
- [ ] Tests unitarios en `ai_service/tests/unit/test_homework_schemas.py`, `backend/tests/unit/test_homework_exercise_schemas.py` y `frontend/tests/homework.test.tsx` pasando al 100%.
- [ ] `pytest`, `ruff check`, `mypy --strict` (en `ai_service` y `backend`) y `npm test` + `npm run build` (en `frontend`) pasando con 0 errores en los archivos tocados y 0 regresiones.
