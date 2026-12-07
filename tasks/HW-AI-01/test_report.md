# Test Report: HW-AI-01 — Contratos Pydantic de Arquetipos Cerrados

## 1. Metadata
- **Task ID**: `HW-AI-01`
- **Tester**: Tester Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

---

## 2. Execution Summary
| Subsystem | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| `ai_service` Tests & Coverage | `pytest --cov=app.schemas.homework` | **PASS** | 98/98 passed (7 new HW-AI-01 + 91 existing, 0 regressions); **95%** coverage on `app/schemas/homework.py` (334/352 statements) |
| `ai_service` Lint & Mypy | `ruff check` + `mypy --strict` | **PASS** | 0 errors across touched files |
| `backend` Tests | `pytest -q` | **PASS** | 63/63 passed (3 new HW-AI-01 + 60 existing, 0 regressions) |
| `backend` Lint & Mypy | `ruff check .` + `mypy app tests` | **PASS** | 0 errors across 56 source files |
| `frontend` Tests & Build | `npm test && npm run build` | **PASS** | 12/12 passed; `tsc -b && vite build` clean; 0 `any` |

---

## 3. Verified Acceptance Scenarios
1. **All 7 Closed Archetypes & GET 3 Seed Compatibility**: Verified valid payloads of `multiple_choice`, `dialogue_response`, `fill_blank_bank`, `word_unscramble`, `bucket_sort`, `short_text_cloze` (Part 4 & Part 5), and `phonics_sound_match` parse cleanly inside `ExerciseUnion` and `HomeworkPackOutput`, and all 50+ single-blank `few_shot_examples` in `get3_curriculum.json` conform strictly to `ExerciseUnion`.
2. **Automatic Rejection of Malformed / Out-of-Range / Free-Chat Payloads**: Verified `ValidationError` is raised for `free_chat`, extra PII fields (`student_name`, `student_email`, `student_full_name`), out-of-range `correct_option_index`, duplicate options, missing `___`, mismatched `word_bank`, invented words in `WordUnscramble`, `< 3` or duplicate items / identical bucket labels in `BucketSort`, mismatched/non-consecutive `[1]..[n]` markers or >3-word Part 5 answers in `ShortTextCloze`, duplicate `exercise_id` in `HomeworkPackOutput`, and inconsistent `HomeworkTokenUsage` totals.
3. **1:1 Cross-Stack Parity**: Automated JSON Schema comparison confirmed `HomeworkGenerationRequest.model_json_schema()` and `HomeworkPackOutput.model_json_schema()` are byte-for-byte identical between `ai_service` and `backend` with zero cross-service imports; TypeScript exhaustive narrowing over `ExerciseUnion` verified in `frontend/tests/homework.test.tsx`.

---

## 4. Security & Privacy Verification
- Zero free-chat archetypes permitted (`extra="forbid"` + closed literal discriminator).
- Zero PII attributes in `HomeworkGenerationRequest` (attempts to pass PII fail validation).
- Zero imports of `ai_service` inside `backend`.
