# Implementation Report: HW-AI-01 — Contratos Pydantic de Arquetipos Cerrados

## 1. Metadata
- **Task ID**: `HW-AI-01`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Status**: `COMPLETED`

---

## 2. Summary of Changes
Se implementaron y replicaron de forma estricta y desacoplada los contratos Pydantic v2 y TypeScript de los **7 arquetipos cerrados** de ejercicios y los contratos de generación/salida de packs de deberes (`HW-AI-01`):

1. **`ai_service/app/schemas/homework.py`** (y re-export en `ai_service/app/schemas/__init__.py`):
   - `BaseExercise` (`extra="forbid"`): `exercise_id`, `curriculum_item_code`, `difficulty_band`, `prompt`, `hint`, `positive_feedback`, `audio_text`.
   - Unión discriminada `ExerciseUnion` (`discriminator="archetype"`) + `ExerciseUnionAdapter`:
     1. `MultipleChoiceExercise` (`multiple_choice`): 2–4 opciones únicas no vacías + `0 <= correct_option_index < len(options)`.
     2. `DialogueResponseExercise` (`dialogue_response`): `speaker_name`, `speaker_line`, 2–3 opciones únicas + índice válido (Movers Part 2).
     3. `FillBlankBankExercise` (`fill_blank_bank`): exige marcador `___`, `word_bank` único (`>= 2` y al menos una respuesta presente cuando `allow_free_typing=False`), `accepted_answers` no vacío.
     4. `WordUnscrambleExercise` (`word_unscramble`): `scrambled_tokens` (`>= 2`) y `accepted_sentences` validando coincidencia exacta de multiconjunto de palabras normalizadas.
     5. `BucketSortExercise` (`bucket_sort`): `bucket_a_label` y `bucket_b_label` distintas + 3–6 `BucketSortItem` únicos con `correct_bucket: "A" | "B"`.
     6. `ShortTextClozeExercise` (`short_text_cloze`): texto con marcadores `[1]..[n]` consecutivos sin duplicados emparejados 1:1 con `ClozeGap`; opciones 2–4 con respuestas pertenecientes a `options` (Movers Part 4) o límite estricto 1–3 palabras cuando `options is None` (Movers Part 5).
     7. `PhonicsSoundMatchExercise` (`phonics_sound_match`): `target_phoneme`, `audio_asset_key`, 2–4 opciones únicas e índice válido (listo para GET 1–2).
   - Contratos de entrada y salida: `HomeworkProfileContext`, `CurriculumItemPromptContext`, `HomeworkGenerationRequest` (**cero PII**, `extra="forbid"`, códigos únicos), `HomeworkTokenUsage` (con `estimated_cost_eur` y `estimated_cost_usd` para `BE-14`) y `HomeworkPackOutput` (`exercise_id` únicos).
2. **Réplica exacta y desacoplada en Backend (`backend/app/homework/exercise_schemas.py` re-exportado en `backend/app/homework/schemas.py`)**:
   - Cero imports desde `ai_service` (Principio 1.2) y paridad 1:1 verificada automáticamente por comparación de JSON Schema (`model_json_schema()`).
3. **Réplica estricta en Frontend (`frontend/src/features/homework/types/exercises.ts`)**:
   - Unión discriminada TypeScript `ExerciseUnion`, los 7 arquetipos, `HomeworkGenerationRequest`, `HomeworkPackOutput`, `HomeworkTokenUsage`, `ALL_HOMEWORK_ARCHETYPES` y guard `isHomeworkArchetype` (0 `any`).

---

## 3. Files Created & Modified
- **Created**:
  - `ai_service/app/schemas/homework.py`
  - `ai_service/tests/unit/test_homework_schemas.py`
  - `backend/app/homework/exercise_schemas.py`
  - `backend/tests/unit/test_homework_exercise_schemas.py`
  - `frontend/src/features/homework/types/exercises.ts`
- **Modified**:
  - `ai_service/app/schemas/__init__.py`
  - `backend/app/homework/schemas.py`
  - `frontend/tests/homework.test.tsx`
- **Migrations Created**: None.

---

## 4. Preflight Checks
- `ai_service`: `pytest` **98/98 PASS** (95% coverage on `app/schemas/homework.py`), `ruff check` **0 errors**, `mypy --strict` **0 issues**.
- `backend`: `pytest` **63/63 PASS** (exact JSON Schema parity + GET 3 `few_shot_examples` verified), `ruff check .` **0 errors**, `mypy app tests` **0 issues** across 56 files.
- `frontend`: `npm test` **12/12 PASS**, `npm run build` (`tsc -b && vite build`) **0 errors**, **0 `any`**.
