# Implementation Report: HW-DATA-01 — Contrato JSON Curricular y Seed Idempotente de GET 3

## 1. Metadata
- **Task ID**: `HW-DATA-01`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-05`
- **Iteration**: `1`
- **Status**: `COMPLETED`

## 2. Summary of Changes
Implemented the multi-level curriculum seed contract, the authentic GET 3 curriculum dataset extracted directly from the academy's 7 local source files (`docs/curriculum-sources/get3/`, git-ignored), and the idempotent CLI loader with selective item versioning and `WeeklyClassLog` safety.

### Created Files
- `backend/app/homework/seeds/schema.py` — Pydantic v2 `CurriculumSeedSchema`, `CurriculumProfileSeedSchema`, `CurriculumUnitSeedSchema`, `CurriculumItemSeedSchema`, and `AllowedArchetype` (closed set of 7 archetypes). Enforces code uniqueness, `paired_unit_code` integrity, `recycles_item_codes` existence & non-self-reference, valid band keys (`support | core | plus`), and `age_max >= age_min`.
- `backend/app/homework/seeds/loader.py` — Async `load_curriculum_seed(db, seed) -> SeedLoadReport` performing idempotent upsert by `code` with canonical JSON diffing, selective `CurriculumItem.version += 1` only on real semantic changes, UUID preservation, zero-delete safety for `WeeklyClassLog` (`RESTRICT`), defensive file validation (`<= 5 MiB`), and CLI `python -m app.homework.seeds.loader --file <ruta.json> [--dry-run]`.
- `backend/app/homework/seeds/get3_curriculum.json` — Complete zero-PII GET 3 curriculum dataset grounded in Get Idiomas' *Team Up Now 3* Booklet, Bridging Modules 1–4, and Mixed-Ability Teacher Guide:
  - **Profile**: `GET_3` (8–10 años, `A1+`, 10 min/session, 7 daily / 10 Friday quiz, 6 closed archetypes excluding `phonics_sound_match`).
  - **Term 1 (6 units, 19 items)**: `GET3-U1` (*New School*), `GET3-U5` (*Hobbies*), `GET3-U2` (*Picnic Time!*), `GET3-BM1` (*Shop Talk*), `GET3-U4` (*All About Jobs*), `GET3-BM2` (*Jobs and Duties*).
  - **Term 2 (3 units, 8 items)**: `GET3-U3` (*Along the River*), `GET3-U6` (*Our Town*), `GET3-BM3` (*Wild World*).
  - **Term 3 (3 units, 8 items)**: `GET3-U7` (*In Roman Times*), `GET3-U8` (*Let's Celebrate!*), `GET3-BM4` (*Story Time*).
  - **Total**: 1 profile, 12 units, 35 atomic items with authentic `target_content`, Spanish-speaker `common_traps`, 3-band `scaffolding_rules`, closed-archetype `few_shot_examples`, and valid `recycles_item_codes`.
- `backend/tests/unit/test_homework_seeds.py` — 12 comprehensive unit & CLI tests covering schema validation, zero-PII verification, clean DB load, strict idempotency, selective versioning, `WeeklyClassLog` referential safety, `--dry-run`, subprocess execution, and error handling.

### Modified Files
- `backend/app/homework/seeds/__init__.py` — Exports schema classes directly and exposes loader symbols lazily via PEP 562 `__getattr__` so `python -m app.homework.seeds.loader` executes with zero `RuntimeWarning`.

## 3. Pre-flight Quality Checks
- `pytest --cov=app/homework/seeds -v`: **49/49 PASSED** (99% coverage in `app/homework/seeds/`, 0 regressions)
- `ruff check .`: **PASSED** (0 errors)
- `mypy app tests` (`strict = true`): **PASSED** (0 issues in 51 source files)
- CLI smoke check (`python -m app.homework.seeds.loader --file app/homework/seeds/get3_curriculum.json --dry-run`): **PASSED** (exit code 0, 0 warnings)

## 4. Known Limitations
- Local PostgreSQL container was not running; run `python -m app.homework.seeds.loader --file app/homework/seeds/get3_curriculum.json` against PostgreSQL after running `alembic upgrade head` in Docker/staging.
