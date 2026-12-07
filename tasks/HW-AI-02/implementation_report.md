# Implementation Report: HW-AI-02 — Grafo `homework_generator_graph` con Guardrails Pedagógicos

## 1. Metadata
- **Task ID**: `HW-AI-02`
- **Implementer**: Implementer Agent
- **Date**: `2026-12-07`
- **Iteration**: `1`
- **Status**: `COMPLETED`

---

## 2. Summary of Changes
Se implementó el motor LangGraph **`homework_generator_graph`** con guardrails deterministas y pedagógicos, trazabilidad de tokens/coste `BE-14` en EUR/USD, cumplimiento ZDR/cero-PII y endpoint interno autenticado, manteniendo aislado el módulo de Writing:

1. **Grafo LangGraph `ai_service/app/graphs/homework_generator/`**:
   - **`state.py`**: `HomeworkGraphState` con request serializado, `prompt_version`, prompts ensamblados, `sanitized_teacher_notes`, `draft_pack`, `validation_errors`, `deterministic_passed`, `guardrail_passed`, `retry_count`, `final_output` y métricas acumuladas de tokens, coste USD/EUR, latencia y ZDR.
   - **`prompts.py`**: `PROMPT_VERSION = "hw_gen_v1.0"` y constructores versionados que inyectan exclusivamente `weekly_items`, `srs_review_items`, `common_traps`, `scaffolding_rules` de la banda solicitada, `band_defaults`, `tone_guidelines` y `few_shot_examples`, imponiendo inglés británico, arquetipos cerrados, mezcla 70/30 en pack diario / cobertura equilibrada en Mini-Quiz del viernes y prohibición absoluta de revelar bandas al alumno.
   - **`mock_generator.py`**: generador determinista offline (`LLM_PROVIDER="mock"`) consciente del currículo, capaz de producir packs válidos de los 7 arquetipos (incluyendo `phonics_sound_match` para GET 1–2), diferenciados por banda (`support | core | plus`), respetando `previous_prompts_to_avoid` y longitudes máximas por edad.
   - **`guardrails.py`**:
     - `validate_deterministic_rules` (Nodo 3, sin LLM): valida `HomeworkPackOutput`, exactitud de `exercise_count`, pertenencia estricta de `curriculum_item_code` y `archetype` (`allowed_archetypes`), consistencia de `difficulty_band`, mezcla `daily` (~70/30) y cobertura completa en `friday_quiz`, ausencia de prompts duplicados (internos y vs. `previous_prompts_to_avoid`), límites de longitud por `age_max` y auditoría anti-PII.
     - `validate_pedagogical_guardrails` (Nodo 4): valida seguridad infantil, prohibición de chat libre/recolección de datos, tono positivo en pistas/feedback, cero fuga de etiquetas de banda, inglés británico (detección de americanismos), trampas pedagógicas (`mustn't` vs `don't have to`, `on + day`, Movers Part 5 de 1–3 palabras) y diferenciación `support | core | plus`.
   - **`nodes.py`**: los 4 nodos (`prepare_syllabus_context_node`, `generate_pack_node`, `deterministic_validator_node`, `pedagogical_guardrail_node`) y `call_homework_llm` con `enforce_zdr_policy`, `ZDRClientManager.get_zdr_headers`, `ZDRClientManager.build_request_payload`, `ZDRClientManager.validate_call_compliance`, soporte `mock` / `gemini` / `openai` y acumulación de tokens/coste entre reintentos.
   - **`pipeline.py`**: `build_homework_generator_graph()`, `homework_generator_graph` compilado con ciclo de hasta `MAX_RETRIES = 2` reintentos con retroalimentación de errores al generador, y `run_homework_generator_pipeline()` con logging estructurado libre de PII y lanzamiento de `HomeworkGenerationError` (HTTP 502) al agotar reintentos.
2. **Autenticación entre servicios y Endpoint Interno**:
   - **`ai_service/app/core/internal_auth.py`**: dependencia `verify_internal_api_key` con verificación en tiempo constante (`hmac.compare_digest`) sobre `X-Internal-API-Key` (y respaldo `Authorization: Bearer`), rechazo `401`/`403` y política *fail-closed* en `ENVIRONMENT="production"`.
   - **`ai_service/app/api/v1/endpoints/homework.py`**: `POST /generate` montado en `/internal/homework/generate` (ruta canónica del backlog) y `/internal/v1/homework/generate` (consistente con `ai_service`).
3. **Extensiones aditivas de observabilidad y errores**:
   - **`ai_service/app/core/token_counter.py`**: añadidos `USD_TO_EUR_RATE`, `usd_to_eur()` y `calculate_cost_eur()`.
   - **`ai_service/app/core/exceptions.py`**: añadidas `InternalAuthError` y `HomeworkGenerationError`.

---

## 3. Files Created & Modified
- **Created**:
  - `ai_service/app/core/internal_auth.py`
  - `ai_service/app/graphs/__init__.py`
  - `ai_service/app/graphs/homework_generator/__init__.py`
  - `ai_service/app/graphs/homework_generator/state.py`
  - `ai_service/app/graphs/homework_generator/prompts.py`
  - `ai_service/app/graphs/homework_generator/guardrails.py`
  - `ai_service/app/graphs/homework_generator/mock_generator.py`
  - `ai_service/app/graphs/homework_generator/nodes.py`
  - `ai_service/app/graphs/homework_generator/pipeline.py`
  - `ai_service/app/api/v1/endpoints/homework.py`
  - `ai_service/tests/unit/test_homework_generator_graph.py`
  - `ai_service/tests/integration/test_homework_api.py`
- **Modified**:
  - `ai_service/app/core/token_counter.py`
  - `ai_service/app/core/exceptions.py`
  - `ai_service/app/api/v1/router.py`
  - `ai_service/app/main.py`
- **Migrations Created**: None.

---

## 4. Preflight Checks
- `pytest` (unit + integration): **121/121 PASS** (23 nuevos tests de `HW-AI-02` + 98 existentes, 0 regresiones).
- Cobertura en módulos nuevos: **88 %** (`pipeline.py` 100 %, `prompts.py` 100 %, `state.py` 100 %, `endpoints/homework.py` 100 %, `guardrails.py` 90 %, `nodes.py` 88 %, `internal_auth.py` 88 %).
- `ruff check` sobre todos los archivos creados/modificados: **0 errors**.
- `mypy --strict app tests/unit/test_homework_generator_graph.py tests/integration/test_homework_api.py`: **0 errors**.
