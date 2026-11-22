# Architecture Decision Record (ADR): ADR-006 Token Consumption Measurement, Budgeting and Reactive Spending Alerts

## 1. Metadata
- **Status**: `Accepted`
- **Date**: `2026-11-22`
- **Authors**: `Documenter Agent / Educational AI Architect`
- **Related Task**: `TASK-2.3`
- **Related Requirements**: `RF-10` / `BE-14`
- **Supercedes / Superceded by**: `N/A`

---

## 2. Context & Problem Statement
El servicio de evaluación pedagógica de redacciones con inteligencia artificial de *Get Idiomas* invoca modelos de lenguaje comerciales de alta capacidad (`gpt-4o`, `claude-3-5-sonnet`, `gemini-1.5-pro`). Cada redacción requiere una cadena secuencial de análisis ortográfico/gramatical, evaluación analítica de rúbricas Cambridge (4 criterios), generación de un modelo ejemplar Banda 5, síntesis de feedback pedagógico y cálculo de probabilidad de texto sintético.

Sin un mecanismo riguroso de control de consumo:
1. **Riesgo de Sobrecoste Incontrolado**: Invocaciones masivas no monitorizadas o bucles imprevistos podrían consumir rápidamente el presupuesto operativo.
2. **Falta de Visibilidad Operativa (RF-10)**: La administración académica carecería de métricas consolidadas sobre el coste real por redacción, tipo de tarea o nivel CEFR.
3. **Ausencia de Salvaguardas Pre-Vuelo**: Los servicios podrían disparar llamadas de inferencia costosas incluso cuando el límite financiero fijado para el ciclo estuviera agotado.

---

## 3. Decision Drivers
- **Desacoplamiento Estricto**: `ai_service` calcula y reporta las métricas técnicas de tokens de entrada/salida y coste estimado según rate cards; `backend` gestiona la gobernanza financiera, almacenamiento persistente, presupuestos y alertas.
- **Inmutabilidad y Auditabilidad**: Los registros de consumo son inmutables para garantizar trazabilidad financiera sin posibilidad de alteración espuria.
- **Reactividad Preventiva**: Sistema de alertas automáticas escalonadas (80% aviso, 100% crítico) y endpoint de pre-flight check (`can_proceed`) para salvaguardar el sistema antes de iniciar tareas pesadas.
- **Transparencia Multimodelo**: Soporte de matrices de tarifas parametrizadas por proveedor y modelo.

---

## 4. Considered Options

### Opción A: Monitorización Exclusiva a través de los Dashboards del Proveedor LLM
- Usar únicamente los paneles web externos de OpenAI / Anthropic / Google Cloud.
- *Descarte*: Impide la atribución granular de costes a redacciones y actividades concretas de la academia, no permite alertas dentro de la plataforma y no proporciona control pre-vuelo a nivel de backend.

### Opción B: Monitorización y Gobernanza Multicapa (TokenCounter en AI Service + ConsumptionManager en Backend)
1. **Medición Técnica en `ai_service` (`core/token_counter.py`)**:
   - Algoritmo de tokenización BPE con rate cards de mercado oficiales.
   - Enriquecimiento de `EvaluationResponse` con el objeto `token_usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`, `model_name`).
   - Endpoint de estimación de tokens `POST /internal/v1/consumption/estimate`.
2. **Persistencia y Gobernanza en `backend` (`models/consumption.py`, `core/consumption.py`)**:
   - Tablas `token_usage_records`, `token_budget_configs`, `token_alert_logs`.
   - Generación reactiva de alertas ante desbordamiento de umbrales en ventanas de 24 horas para evitar fatiga de alertas.
   - Endpoint de pre-flight check `GET /api/v1/consumption/check` que devuelve `can_proceed=False` en estado `EXCEEDED`.
   - Panel de agregación `GET /api/v1/consumption/summary` con desglose por modelo y tipo de operación.

---

## 5. Decision Outcome
Opción elegida: **Opción B (Monitorización y Gobernanza Multicapa)**.

### 5.1. Consecuencias Positivas
- **Aislamiento Arquitectónico**: Cumple plenamente con la regla de oro del proyecto: `ai_service` calcula tokens e inferencia; `backend` gobierna presupuestos y modelos de negocio.
- **Control Presupuestario Proactivo**: El pre-flight check protege al sistema de agotar fondos inadvertidamente.
- **Auditabilidad Financiera**: Registro persistente por entrega (`submission_id`) y tipo de operación.

---

## 6. Security & Compliance
- Los endpoints de consulta y configuración presupuestaria están centralizados en `backend` listos para control RBAC (rol `admin`).
- Las estimaciones de precios no exponen claves API de los proveedores.
- Registros inmutables con timestamps UTC.
