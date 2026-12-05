# Test Report: HW-DATA-01 — Contrato JSON Curricular y Seed Idempotente de GET 3

## 1. Metadata
- **Task ID**: `HW-DATA-01`
- **Tester**: Tester Agent
- **Date**: `2026-12-05`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

## 2. Execution Summary
| Check | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| Full Backend Test Suite | `.venv/bin/pytest --cov=app/homework/seeds -v` | **PASS** | 49/49 passed (12 new HW-DATA-01 + 37 existing, 0 regressions) |
| Seed Module Coverage | `pytest --cov=app/homework/seeds` | **PASS** | **99%** (280/283 statements; `schema.py` 100%, `__init__.py` 100%, `loader.py` 98%) |
| Linter | `.venv/bin/ruff check .` | **PASS** | 0 errors |
| Static Type Check | `.venv/bin/mypy app tests` | **PASS** | 0 issues across 51 source files (`strict = true`) |
| CLI Dry-Run Subprocess | `python -m app.homework.seeds.loader --file app/homework/seeds/get3_curriculum.json --dry-run` | **PASS** | Exit code 0, 0 `RuntimeWarning` |

## 3. Verified Acceptance Scenarios
1. **Strict Cross-Reference & Contract Validation**: Confirmed `CurriculumSeedSchema` rejects unknown/self `paired_unit_code`, unknown/self/duplicate `recycles_item_codes`, duplicate unit/item codes, unknown archetypes (`free_chat`), invalid band keys, and inverted age ranges, while supporting multi-level profiles (`GET_1` + `phonics`).
2. **Clean GET 3 Population**: Confirmed loading `get3_curriculum.json` on an empty DB creates 1 profile (`GET_3`), 12 units (`GET3-U1`, `GET3-U5`, `GET3-U2`, `GET3-BM1`, `GET3-U4`, `GET3-BM2`, `GET3-U3`, `GET3-U6`, `GET3-BM3`, `GET3-U7`, `GET3-U8`, `GET3-BM4`), and 35 items all at `version == 1`.
3. **Strict Idempotency, Selective Versioning & `WeeklyClassLog` Preservation**:
   - Re-loading unchanged JSON yields `items_unchanged == 35`, `items_updated == 0`, identical row counts, and all items at `version == 1`.
   - Re-ordering JSON object keys alone does not trigger spurious updates.
   - Mutating `common_traps` on a `WeeklyClassLog`-referenced item increments ONLY that item to `version == 2` while preserving its UUID and keeping `WeeklyClassLog.curriculum_item_ids` intact.
   - Loading a partial seed never deletes existing historical units or items.
4. **CLI `--dry-run`, Real Load & Error Handling**: Verified `--dry-run` performs zero DB writes, full CLI load commits cleanly, and missing/malformed/empty/directory/schema-invalid inputs return exit code `1` with descriptive stderr messages.

## 4. Security & Privacy Verification
- **Zero PII Audit**: Automated regex check verified zero student names or teacher names from local DOCX guides exist in `backend/app/homework/seeds/get3_curriculum.json`.
- **Closed Archetypes**: `AllowedArchetype` strictly limits profiles to the 7 approved archetypes; `GET_3` enables only the 6 non-phonics archetypes.
- **No Source Leakage**: `docs/curriculum-sources/` remains untracked and ignored by `.gitignore`.
