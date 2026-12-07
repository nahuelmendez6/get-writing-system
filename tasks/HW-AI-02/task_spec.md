# Task Specification: HW-AI-02 — Grafo `homework_generator_graph` con Guardrails Pedagógicos

## 1. Metadata
- **Task ID**: `HW-AI-02`
- **Backlog Reference**: `HW-AI-02` (FASE 2 — TAREA 2.2 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `ai_service` (`ai_service/app/graphs/homework_generator/`, `ai_service/app/api/v1/endpoints/homework.py`, `ai_service/app/core/internal_auth.py`, `ai_service/app/core/token_counter.py`, `ai_service/app/core/exceptions.py`, `ai_service/app/main.py`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular: sin alterar el grafo ni los endpoints del módulo de Writing)
  - `HW-PRINCIPLE-1.2` (Desacoplamiento total vía HTTP interno con contratos Pydantic estrictos)
  - `HW-PRINCIPLE-1.4` (Cero chat libre con menores: únicamente arquetipos cerrados permitidos por el perfil)
  - `HW-PRINCIPLE-1.5` (Privacidad de bandas y menores: ZDR obligatorio, cero PII en prompts/logs/salidas, nunca mencionar bandas al alumno)
  - `HW-AI-01` (Contratos `HomeworkGenerationRequest` y `HomeworkPackOutput`)
  - `HW-AI-02` (Grafo LangGraph `homework_generator_graph`, guardrails pedagógicos, ciclo de reintentos y endpoint interno protegido)
  - `BE-14` (Medición de tokens y coste en EUR/USD por generación incluyendo reintentos)
- **Author**: Planner Agent
- **Date**: `2026-12-07`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Construir y blindar el grafo LangGraph **`homework_generator_graph`** dentro de `ai_service` para generar packs diarios y Mini-Quizzes del viernes 100 % fieles al currículo activo, adaptados a la banda (`support | core | plus`), en inglés británico, seguros para menores y con trazabilidad de versión de prompt y coste (`BE-14`), exponiéndolo mediante el endpoint interno autenticado **`POST /internal/homework/generate`** (y su ruta versionada `/internal/v1/homework/generate`).

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Alignment
- **Contratos Pydantic (`HW-AI-01`)**: `ai_service/app/schemas/homework.py` ya define `HomeworkGenerationRequest`, `HomeworkPackOutput`, `HomeworkTokenUsage`, `ExerciseUnion` (7 arquetipos cerrados) y `ExerciseUnionAdapter` con `extra="forbid"`.
- **Seguridad y privacidad existentes (`SEC-01` / `BE-14`)**:
  - `ai_service/app/core/zdr.py` (`ZDRClientManager`, `enforce_zdr_policy`) se consume sin modificar cabeceras ni políticas ZDR.
  - `ai_service/app/core/sanitizer.py` (`PIISanitizer`) se consume para higienizar `teacher_notes`, `previous_prompts_to_avoid` y auditar la salida generada.
  - `ai_service/app/core/token_counter.py` (`TokenCounter`) se amplía de forma aditiva con conversión USD→EUR (`calculate_cost_eur`, `USD_TO_EUR_RATE`) para poblar `HomeworkTokenUsage.estimated_cost_eur` y `estimated_cost_usd`.
  - `ai_service/app/core/config.py` ya declara `INTERNAL_API_KEY: str | None = None`.
- **Aislamiento**: El nuevo grafo vive en `ai_service/app/graphs/homework_generator/` sin tocar `ai_service/app/graph/` (módulo Writing).

### 3.2. Pre-requisite Tasks
- `HW-AI-01` (`COMPLETED`)
- `BE-14` / `TASK-2.3` (`COMPLETED`)

---

## 4. Implementation Details

### 4.1. LangGraph State & Architecture (`ai_service/app/graphs/homework_generator/`)
Paquete modular con:
- `state.py`: `HomeworkGraphState(TypedDict, total=False)` con:
  - `request` (`dict[str, Any]` serializado desde `HomeworkGenerationRequest`)
  - `prompt_version` (`str`, constante `PROMPT_VERSION = "hw_gen_v1.0"`)
  - `system_prompt` (`str`)
  - `assembled_prompt` (`str`)
  - `sanitized_teacher_notes` (`str | None`)
  - `sanitized_pii_count` (`int`)
  - `draft_pack` (`dict[str, Any] | None`)
  - `validation_errors` (`list[str]`)
  - `deterministic_passed` (`bool`)
  - `guardrail_passed` (`bool`)
  - `retry_count` (`int`, máximo `MAX_RETRIES = 2`)
  - `final_output` (`dict[str, Any] | None`)
  - `model_used` (`str`)
  - `input_tokens` (`int`), `output_tokens` (`int`), `total_tokens` (`int`)
  - `estimated_cost_usd` (`float`), `estimated_cost_eur` (`float`)
  - `latency_ms` (`float`)
  - `zdr_enforced` (`bool`)
- `prompts.py`:
  - Constante `PROMPT_VERSION = "hw_gen_v1.0"`.
  - Constructor de prompt versionado que inyecta **exclusivamente** `weekly_items`, `srs_review_items`, `common_traps`, `scaffolding_rules` de la banda solicitada, `band_defaults` de la banda, `tone_guidelines`, `few_shot_examples`, `teacher_notes` sanitizadas y `previous_prompts_to_avoid` sanitizados.
  - Reglas explícitas de inglés británico, prohibición de vocabulario/gramática no vistos, mezcla pedagógica (~70 % semanal / ~30 % SRS en `daily`, cobertura equilibrada de todos los `weekly_items` en `friday_quiz`), arquetipos cerrados y prohibición de revelar bandas.
- `mock_generator.py`:
  - Generador determinista offline (`LLM_PROVIDER="mock"`) consciente del currículo: construye packs válidos con variedad de arquetipos permitidos por el perfil a partir de `weekly_items`, `srs_review_items`, sus `few_shot_examples`, `target_content` y `common_traps`, diferenciando `support | core | plus`, respetando la mezcla 70/30 en `daily` y cobertura completa en `friday_quiz`, evitando `previous_prompts_to_avoid` y usando inglés británico.
- `nodes.py`:
  1. **`prepare_syllabus_context_node`**: sanitiza `teacher_notes` y `previous_prompts_to_avoid` vía `PIISanitizer.sanitize`, construye `system_prompt` y `assembled_prompt` con `PROMPT_VERSION = "hw_gen_v1.0"`.
  2. **`generate_pack_node`**: invoca al proveedor LLM bajo `enforce_zdr_policy()` con cabeceras `ZDRClientManager.get_zdr_headers()` y payload `ZDRClientManager.build_request_payload()` validado con `ZDRClientManager.validate_call_compliance()`. En reintentos (`retry_count > 0`), inyecta los `validation_errors` exactos como retroalimentación de corrección. Acumula `input_tokens`, `output_tokens`, `estimated_cost_usd` y `estimated_cost_eur` entre intentos.
  3. **`deterministic_validator_node`** (sin LLM):
     - Valida estrictamente el borrador contra `HomeworkPackOutput` / `ExerciseUnionAdapter`.
     - Verifica `len(exercises) == request.exercise_count`.
     - Verifica que todo `curriculum_item_code` pertenezca al conjunto permitido (`weekly_items ∪ srs_review_items`).
     - Verifica que todo `archetype` pertenezca a `profile.allowed_archetypes`.
     - Verifica que todo `difficulty_band == request.difficulty_band`.
     - Verifica distribución pedagógica: en `daily` con `srs_review_items` y `exercise_count >= 4`, incluye tanto foco semanal (≥ 50 %) como repaso SRS (≥ 1 ítem); en `friday_quiz` con `exercise_count >= len(weekly_items)`, cubre todos los `weekly_items`.
     - Verifica ausencia de prompts duplicados dentro del pack y frente a `previous_prompts_to_avoid`.
     - Verifica longitud máxima de prompts y lecturas según `profile.age_max`.
     - Verifica cero fuga de PII en el texto generado mediante `PIISanitizer.sanitize`.
     - Si falla y `retry_count < 2`, incrementa `retry_count` y devuelve errores detallados para el reintento.
  4. **`pedagogical_guardrail_node`**:
     - Seguridad infantil: rechaza vocabulario/temas inapropiados o inseguros y prompts de chat libre/recolección de datos personales.
     - Tono positivo y privacidad de banda: rechaza tono punitivo/negativo en `hint`/`positive_feedback` y rechaza cualquier mención a nombres internos de banda (`support band`, `core band`, `plus band`, `learning_band`, `low ability`, etc.) en campos visibles al alumno.
     - Inglés británico: detecta americanismos prohibidos (`math`, `candy`, `cookies`, `color`, `favorite`, `garbage`, `trash`, `center`, `mom`, `soccer`, `vacation`, `sneakers`, `eraser`, etc.).
     - Trampas pedagógicas:
       - Nunca confundir `mustn't` (prohibición / *not allowed*) con `don't have to` (falta de obligación / *not necessary*) en opciones, huecos o cajas de clasificación.
       - Respetar Movers Part 5 (1–3 palabras en huecos abiertos de `ShortTextClozeExercise`).
       - Evitar errores clásicos en respuestas aceptadas (ej. `in Monday` en lugar de `on Monday`).
     - Diferenciación real `support | core | plus`:
       - `support`: `allow_free_typing=False`, `len(options) <= max_options` (por defecto 3), sin huecos abiertos sin opciones en `ShortTextClozeExercise`, `WordUnscrambleExercise` ≤ 8 tokens.
       - `core`: `allow_free_typing=False` cuando `band_defaults.core.allow_free_typing` es `false`.
       - `plus`: permite hasta 4 opciones, `allow_free_typing=True` y huecos Movers Part 5.
     - Si falla y `retry_count < 2`, incrementa `retry_count` y reenvía los errores al generador; si aprueba, consolida `final_output` con `token_usage` acumulado, `model_used` y `prompt_version`.
- `pipeline.py`:
  - `build_homework_generator_graph()` compilando el `StateGraph(HomeworkGraphState)`:
    `START → prepare_syllabus_context → generate_pack → deterministic_validator → (retry→generate_pack | pass→pedagogical_guardrail | fail→END)` y `pedagogical_guardrail → (retry→generate_pack | pass/fail→END)`.
  - `homework_generator_graph = build_homework_generator_graph()`.
  - `run_homework_generator_pipeline(payload: HomeworkGenerationRequest) -> HomeworkPackOutput`: mide latencia, ejecuta `homework_generator_graph.ainvoke(...)`, registra métricas sin PII y devuelve `HomeworkPackOutput` validado o lanza `HomeworkGenerationError` (HTTP 502) si agota los 2 reintentos sin un pack válido y seguro.

### 4.2. Inter-Service Authentication & Internal Endpoint
- **`ai_service/app/core/internal_auth.py`**:
  - Dependencia FastAPI `verify_internal_api_key` que valida la cabecera `X-Internal-API-Key` (o `Authorization: Bearer <key>`) mediante `hmac.compare_digest`.
  - Si `settings.INTERNAL_API_KEY` está configurada: exige coincidencia exacta (`401` si falta, `403` si es inválida).
  - Si `settings.INTERNAL_API_KEY` está vacía y `settings.ENVIRONMENT == "production"`: rechaza en modo *fail-closed* (`401`).
  - En `development`/`test` sin clave configurada: permite ejecución local registrando aviso (sin exponer secretos).
- **`ai_service/app/api/v1/endpoints/homework.py`**:
  - `POST /generate` protegido por `Depends(verify_internal_api_key)`, request `HomeworkGenerationRequest`, response `HomeworkPackOutput` (HTTP `200`).
  - Montado en:
    - `POST /internal/homework/generate` (ruta canónica del backlog `HW-AI-02`)
    - `POST /internal/v1/homework/generate` (consistente con el prefijo `/internal/v1` de `ai_service`).

---

## 5. Security, Privacy & Compliance
- **Zero Data Retention (ZDR)**: Toda llamada a LLM pasa por `enforce_zdr_policy()` y valida cabeceras y flags ZDR (`store=False`, `store_logs=False`, `X-Zero-Data-Retention: true`) vía `ZDRClientManager`.
- **Cero PII en prompts y logs**: `teacher_notes` y `previous_prompts_to_avoid` se sanitizan con `PIISanitizer` antes de ensamblar el prompt; los logs solo registran códigos curriculares, perfil, banda, conteos, versión de prompt, reintentos, tokens y latencia.
- **Protección entre servicios**: `POST /internal/homework/generate` exige autenticación por clave interna (`X-Internal-API-Key`) con comparación en tiempo constante y *fail-closed* en producción.
- **Cero chat libre y seguridad infantil**: Guardrail determinista y pedagógico bloquea cualquier arquetipo fuera de `allowed_archetypes`, contenido inapropiado o mención de bandas internas antes de devolver la respuesta.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Generación end-to-end válida y rápida (< 12s) con trazabilidad BE-14
- **Given**: Un `HomeworkGenerationRequest` válido de GET 3 (`daily` y `friday_quiz`, en bandas `support`, `core` y `plus`) y una clave `X-Internal-API-Key` válida.
- **When**: Se invoca `POST /internal/homework/generate` (y `/internal/v1/homework/generate`).
- **Then**: Devuelve HTTP 200 en < 12 segundos con `HomeworkPackOutput` válido, `prompt_version == "hw_gen_v1.0"`, `token_usage` (`input_tokens`, `output_tokens`, `total_tokens`, `estimated_cost_eur`, `estimated_cost_usd`), arquetipos permitidos y códigos exclusivamente del request.

### Scenario 2: Mezcla pedagógica 70/30 en pack diario y cobertura completa en Mini-Quiz del viernes
- **Given**: Un pack `daily` con `weekly_items` + `srs_review_items` (`exercise_count=7`) y un `friday_quiz` con múltiples `weekly_items` (`exercise_count=8`).
- **When**: Se ejecuta `homework_generator_graph`.
- **Then**: El pack diario incluye ejercicios semanales (~70 %) y de repaso SRS (~30 %); el Mini-Quiz del viernes cubre todos los `weekly_items` con distribución equilibrada.

### Scenario 3: Validación determinista y ciclo de reintentos (máx. 2 reintentos con feedback)
- **Given**: Un generador LLM simulado que en el intento 1 devuelve un `curriculum_item_code` inventado o un arquetipo no permitido o un prompt duplicado de `previous_prompts_to_avoid`, y en el intento 2 corrige el borrador tras recibir los `validation_errors`.
- **When**: Se ejecuta `homework_generator_graph`.
- **Then**: `deterministic_validator` detecta el error, reintenta enviando el error al generador, aprueba el intento 2 (`retry_count == 1`), acumula los tokens de ambos intentos y retorna un pack válido; si falla 3 veces (2 reintentos agotados), lanza `HomeworkGenerationError` (HTTP 502) sin retornar un pack inválido.

### Scenario 4: Guardrails pedagógicos (seguridad infantil, tono, inglés británico, `mustn't` vs `don't have to`, Movers Part 5 y diferenciación de bandas)
- **Given**: Borradores con defectos pedagógicos específicos (confusión `mustn't`/`don't have to`, americanismo `math`/`candy`, fuga de etiqueta `"support band"`, tono negativo, `allow_free_typing=True` en banda `support`, contenido inseguro).
- **When**: Pasan por `pedagogical_guardrail`.
- **Then**: Cada defecto es bloqueado con mensaje accionable que dispara el ciclo de reintentos hasta producir un pack seguro y pedagógicamente correcto.

### Scenario 5: Autenticación interna, ZDR y cero PII en prompts/logs
- **Given**: `INTERNAL_API_KEY` configurada y un request con PII accidental dentro de `teacher_notes` (ej. email, teléfono, nombre del alumno).
- **When**: Se invoca el endpoint sin clave (`401`), con clave incorrecta (`403`) y con clave válida (`200`).
- **Then**: Las llamadas no autorizadas se rechazan, la PII es redactada por `PIISanitizer` antes de llegar al prompt/LLM, los logs no contienen PII ni `teacher_notes` en claro, y se valida el cumplimiento ZDR.

---

## 7. Definition of Done Checklist
- [ ] `ai_service/app/graphs/homework_generator/` implementado con `HomeworkGraphState`, los 4 nodos (`prepare_syllabus_context`, `generate_pack`, `deterministic_validator`, `pedagogical_guardrail`), ciclo de reintentos (máx. 2) y `homework_generator_graph` compilado.
- [ ] `POST /internal/homework/generate` (y `/internal/v1/homework/generate`) protegido con `verify_internal_api_key`, ZDR y `token_usage` (`input_tokens`, `output_tokens`, `estimated_cost_eur`).
- [ ] Tests unitarios e integración cubriendo los 4 nodos, ciclo de reintentos, todos los guardrails pedagógicos, mezcla `daily` / `friday_quiz`, diferenciación `support | core | plus`, PII/ZDR y autenticación interna (≥ 80 % cobertura en los nuevos módulos).
- [ ] `pytest`, `ruff check` y `mypy --strict` pasando al 100 % sin regresiones en la suite existente de `ai_service`.
- [ ] Documentación actualizada (`CHANGELOG.md`, `ai_service/README.md`, `ai_service/openapi.json`) y commits atómicos siguiendo Conventional Commits.
