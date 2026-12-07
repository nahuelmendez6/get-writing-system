# Test Report: HW-BE-02 — API REST de Catálogo Curricular, Bandas Privadas y Parte Semanal

## 1. Metadata
- **Task ID**: `HW-BE-02`
- **Tester**: Tester Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

---

## 2. Execution Summary
| Check | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| Full Backend Test Suite | `coverage run --concurrency=greenlet,thread -m pytest -q` | **PASS** | 60/60 passed (11 new HW-BE-02 unit/integration tests + 49 existing, 0 regressions) |
| Module Coverage | `coverage report --include="app/homework/*,app/core/security.py,app/core/exceptions.py" -m` | **PASS** | **98%** (919/934 statements: `routers.py` 100%, `schemas.py` 100%, `models.py` 100%, `repositories.py` 99%, `exceptions.py` 98%, `services.py` 97%, `security.py` 95%) |
| Linter | `.venv/bin/ruff check .` | **PASS** | 0 errors |
| Formatter | `.venv/bin/ruff format --check ...` | **PASS** | 14 files formatted cleanly |
| Static Type Check | `.venv/bin/mypy app tests` | **PASS** | 0 issues across 54 source files (`strict = true`) |

---

## 3. Verified Acceptance Scenarios
1. **Curriculum Catalog & Covered Weeks**: Verified `GET /api/v1/homework/curriculum/profiles` lists profiles ordered by `code` (`GET_1`, `GET_3`) without nested tree bloat, and `GET /api/v1/homework/curriculum/profiles/{profile_id}/tree?course_id=...` returns ordered units `(term, sort_order)` and items `(sort_order)` annotated chronologically with `covered_weeks` (`weekly_log_id`, `week_start_date`, `status`).
2. **Private Learning Bands & Roster**: Verified `GET /api/v1/homework/courses/{course_id}/roster` returns students ordered by `full_name` with private `learning_band` while minimizing PII (no `email`, `password_hash`, `birth_date`, `guardian_consent_json`), and `PATCH /api/v1/homework/courses/{course_id}/enrollments/{student_id}/band` persists updates (`support | core | plus`) for `ADMIN` and assigned `TEACHER` (`422` on invalid enum).
3. **Weekly Class Log Lifecycle & Publish Hook**: Verified draft creation (`201`, item deduplication), course history ordering (`week_start_date DESC`), detail retrieval (`200`), draft and controlled published updates (`PATCH`, explicit `null` note clearing, `409` on attempting to empty items of a published log), and publication (`POST /publish` setting `status=published`, UTC `published_at`, and invoking `on_weekly_log_published`).
4. **RBAC & Auth Matrix (`401` / `403`)**:
   - Missing token, malformed/tampered JWT, `alg=none`, expired JWT, unknown user UUID, and inactive user all return `401 Unauthorized` with `WWW-Authenticate: Bearer`.
   - `STUDENT` receives `403 Forbidden` across all 9 `HW-BE-02` endpoints with zero `learning_band` leakage in responses; `CourseEnrollmentPublicSchema` verified never to serialize `learning_band`.
   - Unassigned `TEACHER` receives `403 Forbidden` across all course- and log-scoped endpoints (including `GET /tree?course_id=...`).
   - `ADMIN` and assigned `TEACHER` succeed across authorized routes.
5. **Error Handling (`400` / `404` / `409`) & Zero Regressions**:
   - Unknown profile/course/enrollment/log/item IDs return `404 Not Found`.
   - Selecting items from another profile (`GET_1` on a `GET_3` course) returns `400 Bad Request` (`CURRICULUM_PROFILE_MISMATCH`).
   - Duplicate `(course_id, week_start_date)` returns `409 Conflict` (`WEEKLY_LOG_ALREADY_EXISTS`); publishing a 0-item draft returns `409 Conflict` (`WEEKLY_LOG_EMPTY_ITEMS`); re-publishing returns `409 Conflict` (`WEEKLY_LOG_ALREADY_PUBLISHED`).
   - All pre-existing Writing (`rubrics`, `consumption`, `health`, `privacy`) tests remain green.

---

## 4. Security & Privacy Verification
- **Zero PII in JWT & Hook Logs**: `TokenPayload` contains strictly `sub`, `role`, `type`, `iat`, `exp`; `on_weekly_log_published` logs only UUIDs and `item_count`.
- **Constant-Time HMAC Verification**: `decode_access_token` uses `hmac.compare_digest` and rejects non-`HS256` headers.
- **`learning_band` Privacy**: Strictly isolated to `ADMIN` and assigned `TEACHER` responses; excluded from `CourseEnrollmentPublicSchema`.
