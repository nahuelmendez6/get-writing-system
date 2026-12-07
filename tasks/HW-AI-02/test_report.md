# Test Report: HW-AI-02 — Grafo `homework_generator_graph` con Guardrails Pedagógicos

## 1. Metadata
- **Task ID**: `HW-AI-02`
- **Tester**: Tester Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Verdict**: `APPROVED`

---

## 2. Execution Summary
| Subsystem | Command | Result | Details |
| :--- | :--- | :--- | :--- |
| `ai_service` Tests & Coverage | `pytest -v --cov=app.graphs.homework_generator --cov=app.core.internal_auth --cov=app.api.v1.endpoints.homework` | **PASS** | **121/121** passed (23 nuevos `HW-AI-02` + 98 existentes, 0 regresiones, 4.32s); **88 %** cobertura global (`pipeline.py` 100 %, `prompts.py` 100 %, `state.py` 100 %, `endpoints/homework.py` 100 %, `guardrails.py` 90 %, `nodes.py` 88 %, `internal_auth.py` 88 %) |
| `ai_service` Lint | `ruff check` (archivos tocados) | **PASS** | 0 errors |
| `ai_service` Typecheck | `mypy --strict app tests/unit/test_homework_generator_graph.py tests/integration/test_homework_api.py` | **PASS** | 0 errors en 60 archivos |
| `backend` Regression Suite | `pytest -q` | **PASS** | **63/63** passed (0 regresiones) |

---

## 3. Verified Acceptance Scenarios
1. **End-to-End Generation < 12s & BE-14 Cost Observability**: Verified `POST /internal/homework/generate` and `POST /internal/v1/homework/generate` return HTTP 200 in well under 12s with valid `HomeworkPackOutput`, `prompt_version == "hw_gen_v1.0"`, `model_used`, and `token_usage` (`input_tokens`, `output_tokens`, `total_tokens`, `estimated_cost_eur`, `estimated_cost_usd`).
2. **Pedagogical Mix (~70/30 Daily) & Balanced Friday Mini-Quiz**: Verified daily packs with `srs_review_items` blend weekly focus (~70 %) and SRS review (~30 %) across `support`, `core`, and `plus`; Friday Mini-Quizzes cover 100 % of `weekly_items` evenly; GET 3 real seed (`get3_curriculum.json`) and GET 1 `phonics_sound_match` generate valid packs.
3. **Deterministic Validation & Bounded Retry Loop (Max 2 Retries)**: Verified Node 3 rejects unknown `curriculum_item_code`, disallowed archetypes, duplicate prompts (`previous_prompts_to_avoid` and intra-pack), age-length overflows, and PII leakage; confirmed feedback-driven retry loop recovers cleanly within 2 retries accumulating tokens across all attempts, and raises HTTP 502 (`HOMEWORK_GENERATION_FAILED`) when retries are exhausted.
4. **Pedagogical Guardrails**: Verified Node 4 blocks `mustn't` vs `don't have to` confusion (across multiple choice, fill blank, and bucket sort), Americanisms (`math`, `favorite`, `candy`, `color`), child-unsafe vocabulary, free-chat prompts, discouraging tone, internal band-label leakage, `in + day` preposition traps, and band differentiation violations (`support`/`core` `allow_free_typing=True`, `support` open cloze gaps).
5. **Inter-Service Auth, ZDR & Zero PII in Logs**: Verified `X-Internal-API-Key` & `Authorization: Bearer` return `401` (missing), `403` (invalid), `200` (valid), and fail-closed `401` in `ENVIRONMENT="production"` when unset; confirmed `ZDRClientManager` headers and OpenAI `store=False` / Gemini `X-Goog-Data-Governance: no-training` compliance; confirmed PII injected in `teacher_notes` is redacted before prompts and absent from logs and outputs.

---

## 4. Security & Privacy Verification
- Zero Data Retention (ZDR) validated for `mock`, `openai`, and `gemini` execution paths without modifying `core/zdr.py`.
- Zero PII in prompts, logs, and responses; `extra="forbid"` rejects injected PII fields with HTTP 422.
- Zero regression in Writing evaluation endpoints (`/internal/v1/evaluate`).
