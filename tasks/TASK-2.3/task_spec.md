# Task Specification: TASK-2.3 — Control de Consumo y Alertas de Tokens (BE-14 / RF-10)

## 1. Metadata
- **Task ID**: `TASK-2.3`
- **Backlog Reference**: `BE-14`
- **Module / Target Component**: `fullstack` (`backend` & `ai_service`)
- **Related Requirements**: `RF-10` (Panel de control de consumo de tokens y alertas de límite de gasto)
- **Author**: Planner Agent
- **Date**: `2026-11-22`
- **Status**: `PLANNED`

---

## 2. Objective & Summary
Implementar la infraestructura completa de auditoría, control de costes y medición de consumo de tokens para el sistema de corrección de Get Idiomas:
1. **Medición Precisa de Tokens en `ai_service` (`ai_service/app/core/token_counter.py`)**:
   - Estimación y conteo determinista de tokens de entrada (prompts del sistema, instrucciones, criterios, texto del estudiante) y tokens de salida (anotaciones de error, justificaciones pedagógicas, redacción modelo Banda 5, dictamen de autoría IA).
   - Rate cards por modelo (`gpt-4o`, `gpt-4o-mini`, `claude-3-5-sonnet`, `gemini-1.5-pro`, `mock`) con cálculo de coste monetario estimado en USD.
   - Enriquecimiento de `EvaluationResponse` y `EvaluationState` con métricas de consumo (`prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`, `model_name`).
   - Endpoint de estimación previa de tokens `POST /api/v1/consumption/estimate`.
2. **Persistencia y Modelado en Base de Datos (`backend/app/models/consumption.py`)**:
   - Entidad `TokenUsageRecord`: Registro inmutable de cada consumo (UUID, submission_id, operation_type, model_name, provider, prompt_tokens, completion_tokens, total_tokens, estimated_cost_usd, metadata_json, created_at).
   - Entidad `TokenBudgetConfig`: Configuración de límites presupuestarios (periodo diario/mensual/global, max_budget_usd, warning_threshold_pct=80.0, critical_threshold_pct=100.0, is_active).
   - Entidad `TokenAlertLog`: Historial de alertas reactivas generadas automáticamente ante desbordamiento de umbrales presupuestarios (alert_level `WARNING`/`CRITICAL`, spend actual, límite, porcentaje, estado de confirmación).
   - Migración de Alembic `002_create_token_usage_and_budget_tables.py` con `upgrade()` y `downgrade()` reversibles.
3. **Servicio y Endpoints Internos de Control de Consumo (`backend/app/api/v1/endpoints/consumption.py`)**:
   - `POST /api/v1/consumption/records`: Registro de consumo procedente del motor de IA o Celery workers con chequeo automático de umbrales.
   - `GET /api/v1/consumption/records`: Listado paginado y filtrable de registros de consumo.
   - `GET /api/v1/consumption/summary`: Resumen analítico acumulado para el Panel de Control (tokens de entrada/salida, coste monetario total, desglose por modelo y tipo de tarea).
   - `GET /api/v1/consumption/budget`: Estado del presupuesto actual, porcentaje utilizado y estado (`NORMAL`, `WARNING`, `EXCEEDED`).
   - `POST /api/v1/consumption/budget`: Configuración o ajuste de límites presupuestarios por el administrador.
   - `GET /api/v1/consumption/alerts`: Historial de alertas de gasto.
   - `POST /api/v1/consumption/alerts/{alert_id}/acknowledge`: Reconocimiento / acuse de recibo de alertas por parte del administrador.
   - `GET /api/v1/consumption/check`: Endpoint pre-flight para validar si el sistema dispone de saldo presupuestario antes de iniciar tareas de inferencia pesadas.

---

## 3. Technical Analysis & Pre-requisites
- **Existing Codebase Dependencies**:
  - `TASK-1.1`: `backend/app/core/models.py` (BaseModel con UUID y TimestampMixin).
  - `TASK-1.2`: Grafo LangGraph y schemas de evaluación en `ai_service`.
  - `TASK-1.3`: Rúbricas Cambridge y esquemas de evaluación en backend.
  - `TASK-2.1`: Módulo de Benchmark con simulación masiva de redacciones.
  - `TASK-2.2`: Filtro PII y directivas ZDR en `ai_service/app/core`.
- **Pre-requisite Tasks**: `TASK-1.1`, `TASK-1.2`, `TASK-1.3`, `TASK-2.1`, `TASK-2.2` (`COMPLETED`).
- **Knowledge References**:
  - [PROJECT_CONTEXT.md](file:///home/nahuel/projects/get/project-root/.agent-system/knowledge/PROJECT_CONTEXT.md) (Sección 4: Rol Administrador y monitorización de consumo).
  - [ARCHITECTURE.md](file:///home/nahuel/projects/get/project-root/.agent-system/knowledge/ARCHITECTURE.md) (Sección 2: EvaluationJob tokens).
  - [functional-and-non-functional-requirements.md](file:///home/nahuel/projects/get/project-root/docs/requirements/functional-and-non-functional-requirements.md) (`RF-10`).

---

## 4. Implementation Details

### 4.1. Módulo de Medición de Tokens en AI Service (`ai_service/app/core/token_counter.py`)
- Clase `TokenCounter`:
  - Algoritmo de estimación de tokens compatible con BPE/GPT/Claude:
    - Normalización y conteo por fragmentos morfológicos y patrones de puntuación.
    - Ratio calibrado para idioma inglés (~3.8 caracteres por token o ~1.3 tokens por palabra en lenguaje formal Cambridge).
  - Rate Cards de Modelos (Precios por millón de tokens):
    - `gpt-4o`: Input $2.50 / 1M, Output $10.00 / 1M.
    - `gpt-4o-mini`: Input $0.15 / 1M, Output $0.60 / 1M.
    - `claude-3-5-sonnet`: Input $3.00 / 1M, Output $15.00 / 1M.
    - `gemini-1.5-pro`: Input $1.25 / 1M, Output $5.00 / 1M.
    - `mock`: Coste simbólico o cero.
  - Métodos:
    - `count_tokens(text: str) -> int`
    - `calculate_cost(prompt_tokens: int, completion_tokens: int, model_name: str) -> float`
    - `estimate_evaluation_tokens(input_text: str, level: str, text_type: str) -> TokenEstimateResult`
- Integración en `ai_service/app/schemas/response.py`:
  - Modelo `TokenUsageMetrics`: `prompt_tokens: int`, `completion_tokens: int`, `total_tokens: int`, `estimated_cost_usd: float`, `model_name: str`.
  - Campo añadido en `EvaluationResponse`: `token_usage: TokenUsageMetrics`.
- Integración en LangGraph `ai_service/app/graph/pipeline.py`:
  - Recolección de tokens reales/estimados al completar los nodos y actualización del state.

### 4.2. Modelos Relacionales en Backend (`backend/app/models/consumption.py`)
- `TokenUsageRecord`:
  - `id`: UUID Primary Key
  - `submission_id`: String(100), nullable, indexado
  - `operation_type`: String(50), indexado (`writing_evaluation`, `ocr_transcription`, `ai_detection`, `benchmark`)
  - `provider`: String(50) (`openai`, `anthropic`, `gemini`, `mock`)
  - `model_name`: String(100)
  - `prompt_tokens`: Integer, nullable=False
  - `completion_tokens`: Integer, nullable=False
  - `total_tokens`: Integer, nullable=False
  - `estimated_cost_usd`: Float, nullable=False
  - `metadata_json`: JSON / JSONB con detalle opcional de nodos
  - Timestamps (`created_at`, `updated_at`)
- `TokenBudgetConfig`:
  - `id`: UUID Primary Key
  - `name`: String(100)
  - `period`: String(20) (`daily`, `monthly`, `all_time`)
  - `max_budget_usd`: Float, nullable=False
  - `warning_threshold_pct`: Float, default 80.0
  - `critical_threshold_pct`: Float, default 100.0
  - `is_active`: Boolean, default True
  - Timestamps (`created_at`, `updated_at`)
- `TokenAlertLog`:
  - `id`: UUID Primary Key
  - `budget_config_id`: Foreign Key a `TokenBudgetConfig.id`
  - `alert_level`: String(20) (`WARNING`, `CRITICAL`)
  - `current_spend_usd`: Float, nullable=False
  - `budget_limit_usd`: Float, nullable=False
  - `percentage_used`: Float, nullable=False
  - `message`: Text, nullable=False
  - `is_acknowledged`: Boolean, default False
  - Timestamps (`created_at`, `updated_at`)

### 4.3. Migración Alembic (`backend/alembic/versions/002_create_token_usage_and_budget_tables.py`)
- Creación segura de tablas `token_usage_records`, `token_budget_configs`, `token_alert_logs`.
- Índices para consultas analíticas de alto rendimiento (`submission_id`, `created_at`, `operation_type`).
- Método `downgrade()` con eliminación ordenada respetando claves foráneas.

### 4.4. Lógica de Servicio y Control Presupuestario (`backend/app/core/consumption.py`)
- `ConsumptionManager`:
  - `record_usage(session, usage_in) -> TokenUsageRecord`:
    - Inserta el registro de tokens.
    - Consulta la configuración presupuestaria activa.
    - Calcula el gasto total acumulado en el periodo del presupuesto.
    - Compara contra `warning_threshold_pct` y `critical_threshold_pct`.
    - Si se supera un umbral y no se ha emitido alerta reciente en ese nivel, inserta automáticamente `TokenAlertLog`.
  - `get_summary(session, start_date, end_date) -> ConsumptionSummaryResponse`:
    - Agrega sumas de `prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`.
    - Desglosa consumo por modelo (`by_model`) y por tipo de operación (`by_operation`).
  - `check_budget(session) -> BudgetCheckResponse`:
    - Devuelve `can_proceed: bool`, `status: Literal["NORMAL", "WARNING", "EXCEEDED"]`, `current_spend_usd`, `budget_limit_usd`, `percentage_used`.

### 4.5. Esquemas Pydantic y Endpoints REST en Backend
- Esquemas (`backend/app/schemas/consumption.py`):
  - `TokenUsageCreate`, `TokenUsageResponse`, `ConsumptionSummaryResponse`, `TokenBudgetConfigCreate`, `TokenBudgetConfigResponse`, `BudgetStatusResponse`, `TokenAlertResponse`, `BudgetCheckResponse`.
- Endpoints en `backend/app/api/v1/endpoints/consumption.py`:
  - Rutas REST integradas en el router general de la API v1.

---

## 5. Security & Architectural Governance
- Endpoints administrativos listos para autorización RBAC en Fases subsiguientes.
- Cero acoplamiento indebido: `backend` no realiza llamadas a LLM ni asume el conteo interno; `ai_service` emite las métricas y `backend` ejerce la gobernanza financiera y alertas.
- Registros inmutables para cumplir con principios de no repudio y auditoría financiera.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Medición precisa de tokens de entrada y salida en ai_service
- **Given**: Una redacción de estudiante y los prompts del grafo LangGraph a evaluar.
- **When**: Se procesa la evaluación o se consulta el estimador de tokens.
- **Then**: El sistema cuantifica los tokens de entrada (prompt), los tokens de salida generados (correcciones, modelo ejemplar, feedback, detección de IA) y calcula el coste estimado en USD según el rate card del modelo.

### Scenario 2: Persistencia de consumo de tokens en Backend
- **Given**: Una llamada interna con las métricas de consumo de una redacción o tarea de evaluación.
- **When**: Se invoca `POST /api/v1/consumption/records` en backend.
- **Then**: Se almacena de forma inmutable el registro en `token_usage_records` con UUID, submission_id, operación, modelo, proveedor, tokens prompt/completion y coste, devolviendo HTTP 201.

### Scenario 3: Disparo automático de alertas ante superación de umbrales presupuestarios
- **Given**: Una configuración de presupuesto mensual de $10.00 con umbral de aviso al 80% y crítico al 100%.
- **When**: Nuevos consumos elevan el gasto acumulado por encima de $8.00 o $10.00.
- **Then**: El sistema genera de forma reactiva un registro en `token_alert_logs` con nivel WARNING o CRITICAL indicando el porcentaje consumido, monto actual y mensaje explicativo.

### Scenario 4: Consulta de resumen agregado para Panel de Control (RF-10)
- **Given**: Múltiples registros de consumo almacenados en la base de datos.
- **When**: El usuario administrador consulta `GET /api/v1/consumption/summary`.
- **Then**: La API devuelve la agregación total de tokens de entrada, salida, coste monetario acumulado y desglose analítico por modelo y tipo de operación.

### Scenario 5: Pre-flight check de disponibilidad presupuestaria
- **Given**: Un presupuesto con límite estricto que ha sido sobrepasado o tiene margen suficiente.
- **When**: Un worker o servicio consulta `GET /api/v1/consumption/check` antes de disparar un lote de inferencia.
- **Then**: La API responde con `can_proceed=True` si hay margen suficiente o `can_proceed=False` con status `EXCEEDED` cuando se ha agotado el presupuesto.

---

## 7. Definition of Done Checklist
- [ ] `ai_service/app/core/token_counter.py` implementado con soporte multimodelo y rate cards.
- [ ] `EvaluationResponse` y `EvaluationState` enriquecidos con métricas `TokenUsageMetrics`.
- [ ] Endpoint `POST /api/v1/consumption/estimate` implementado en `ai_service`.
- [ ] Entidades `TokenUsageRecord`, `TokenBudgetConfig` y `TokenAlertLog` implementadas en `backend/app/models/consumption.py`.
- [ ] Migración de base de datos Alembic `002_create_token_usage_and_budget_tables.py` generada y probada.
- [ ] Gestor de consumo `backend/app/core/consumption.py` implementado con emisión automática de alertas.
- [ ] Endpoints REST en `backend/app/api/v1/endpoints/consumption.py` operativos y documentados.
- [ ] Suite de pruebas unitarias e integración en `ai_service` y `backend` cubriendo todos los escenarios de consumo.
- [ ] Todas las pruebas verdes (100% passed) y cero regresiones.
- [ ] Verificación estricta de linter (`ruff check .`) y tipado (`mypy --strict`) sin errores.
- [ ] ADR-006 documentado, OpenAPI sincronizado y `CHANGELOG.md` actualizado.