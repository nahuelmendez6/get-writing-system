# ESPECIFICACIÓN Y BACKLOG DE IMPLEMENTACIÓN
## Agente 3: Deberes Inteligentes — Plataforma Get Idiomas

**Versión:** 1.0  
**Alcance del piloto:** Nivel GET 3 (1 trimestre completo: Booklet + Bridging Modules 1–4).

**Base técnica compartida:** Plataforma de corrección de Writings (FastAPI + PostgreSQL + Redis + Celery/Celery Beat + LangGraph ai_service + React + TypeScript + S3/Hetzner Object Storage).

**Roles:** `ADMIN`, `TEACHER`, `STUDENT` (+ acceso por token seguro para alumnos pequeños y enlace de solo lectura para familias).

**Metodología:** Funcionalidades verticales + estrategia IA First + flujo multiagente:

`planner_agent → implementer_agent ↔ tester_agent → documentador → commiteador`

**Convención de identificadores permanentes:**

| Prefijo | Área |
|---|---|
| `HW-BE` | Backend |
| `HW-FE` | Frontend |
| `HW-AI` | Microservicio IA |
| `HW-DATA` | Currículo y Seeds |
| `HW-QA` | Validación pedagógica y pruebas |
| `HW-SEC` | Privacidad y menores |
| `HW-OPS` | Infraestructura y despliegue |

---

# 1. PRINCIPIOS ARQUITECTÓNICOS OBLIGATORIOS

Durante toda la implementación se deben respetar estrictamente estas reglas:

### 1.1. Aislamiento modular

Toda la lógica de backend vive en `backend/app/homework/` y la de frontend en `frontend/src/features/homework/`, reutilizando:

- `User`
- `Course`
- `CourseEnrollment` / `StudentLicense`
- JWT / RBAC
- Control de gasto IA (`BE-14`)
- Almacenamiento S3 (`BE-08`)

Sin alterar el módulo de Writing.

### 1.2. Desacoplamiento total del motor IA

`backend/` jamás importa código de LangGraph.

La comunicación con `ai_service/` se realiza exclusivamente vía HTTP interno (red privada Hetzner), utilizando contratos Pydantic estrictos.

### 1.3. Generación IA asíncrona, evaluación determinista

- `ai_service` genera ejercicios y resúmenes en segundo plano.
- `backend` evalúa las respuestas del alumno y calcula la repetición espaciada (SRS) de forma determinista en PostgreSQL.
- No se consumen tokens de IA durante la sesión del alumno.

### 1.4. Cero chat libre con menores

La interfaz del alumno solo renderiza los 7 arquetipos interactivos cerrados definidos en `ExerciseUnion`.

### 1.5. Privacidad de bandas y menores (RGPD/ZDR)

`learning_band` (`support | core | plus`) es estrictamente privado para `ADMIN` y `TEACHER` asignado.

Ningún prompt enviado a `ai_service`, ningún log y ninguna URL de token contendrá datos personales identificativos (PII) del menor.

### 1.6. Transparencia docente total

Todos los packs generados y cada intento del alumno se persisten para que el profesor disponga de una Vista Espejo exacta.

---

# 2. ORGANIZACIÓN GENERAL POR FASES

| Fase | Descripción | Prioridad piloto GET 3 | Estimación (flujo multiagente) |
|---|---|---|---|
| 1 | Base curricular multi-nivel, bandas privadas y panel semanal docente | Must Have | 3–4 días |
| 2 | Motor IA (`ai_service`), arquetipos cerrados y benchmark pedagógico (IA First) | Must Have | 4–5 días |
| 3 | Motor determinista, enlaces semanales y Player del alumno | Must Have | 5–6 días |
| 4 | Repetición espaciada (SRS), Mini-Quiz viernes, resumen familias y alertas | Must Have | 5–6 días |
| 5 | Seguridad/RGPD menores, métricas de piloto y despliegue en Hetzner | Must Have | 2–3 días |
| 6 | Escalado multi-nivel (ingesta asistida de PDFs) y audio Phonics (GET 1–2) | Post-Piloto | 4–5 días |

---

# 3. BACKLOG DE IMPLEMENTACIÓN

# FASE 1. BASE CURRICULAR MULTI-NIVEL Y PANEL SEMANAL DOCENTE

**Objetivo:** Construir un catálogo curricular estructurado válido para cualquier nivel (GET 1–6 y adolescentes), cargar el currículo real de GET 3 y permitir que el docente marque lo visto en clase en menos de 60 segundos.

## TAREA 1.1. Modelado Curricular, Bandas Privadas y Registro Semanal

**Identificador:** `HW-BE-01`  
**Prioridad:** Must Have  
**Dependencias:** `BE-02` (Base de datos/ORM), `BE-05` (Cursos y Matrículas).

### Subtareas

**Estructura del módulo aislado**

- [ ] Crear paquete `backend/app/homework/` con submódulos `models.py`, `schemas.py`, `repositories.py`, `services.py`, `routers.py` y `seeds/`.
- [ ] Registrar router `/api/v1/homework` en la aplicación FastAPI principal.

**Modelos SQLAlchemy 2.x (UUID + created_at + updated_at)**

- [ ] Crear `CurriculumProfile`:
  - `code` (unique, ej. GET_3).
  - `name`.
  - `age_min`.
  - `age_max`.
  - `cefr_level`.
  - `session_minutes_target`.
  - `exercises_per_daily_pack`.
  - `exercises_per_friday_quiz`.
  - `allowed_archetypes` (JSONB).
  - `band_defaults` (JSONB).
  - `tone_guidelines` (Text).

- [ ] Crear `CurriculumUnit`:
  - `profile_id` (FK).
  - `code` (unique).
  - `title`.
  - `unit_type` (Enum: `book | bridging | phonics`).
  - `term` (int 1–3).
  - `sort_order`.
  - `paired_unit_code` (nullable).

- [ ] Crear `CurriculumItem`:
  - `unit_id` (FK).
  - `code` (unique).
  - `title`.
  - `item_type` (Enum: `vocabulary | grammar | phonics | bridging | reading_writing | listening`).
  - `target_content` (JSONB).
  - `common_traps` (JSONB).
  - `scaffolding_rules` (JSONB).
  - `few_shot_examples` (JSONB).
  - `recycles_item_codes` (JSONB).
  - `sort_order`.
  - `version`.

- [ ] Vincular opcionalmente `Course` con `curriculum_profile_id` (FK nullable para no romper cursos existentes de Writing).
- [ ] Añadir columna `learning_band` (Enum: `support | core | plus`, default `core`, nullable=False) a `CourseEnrollment` / `StudentLicense`.

- [ ] Crear `WeeklyClassLog`:
  - `course_id` (FK).
  - `teacher_id` (FK).
  - `week_start_date` (Date).
  - `curriculum_item_ids` (JSONB o tabla puente `weekly_log_items`).
  - `teacher_notes` (Text nullable).
  - `status` (Enum: `draft | published`).
  - `published_at`.

- [ ] Añadir restricción única `(course_id, week_start_date)` e índices de consulta frecuente.

**Migraciones y tests**

- [ ] Generar migración Alembic y comprobar `upgrade head` y `downgrade -1`.
- [ ] Escribir tests unitarios de creación, relaciones, unicidad y rollback en PostgreSQL.

### Criterios de aceptación

- Se pueden almacenar múltiples perfiles de nivel (GET 1–GET 6, Teens) con unidades de libro, Bridging y Phonics.
- Cada matrícula soporta `learning_band` privado con valor por defecto `core`.
- La migración aplica y revierte limpiamente sin afectar tablas de Writing.

---

## TAREA 1.2. Contrato JSON Curricular y Seed Idempotente de GET 3

**Identificador:** `HW-DATA-01`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-01`.

### Subtareas

**Esquema estándar multi-nivel**

- [ ] Definir esquema Pydantic/JSON `CurriculumSeedSchema` válido para cualquier nivel de la academia.
- [ ] Validar referencias internas (`paired_unit_code`, `recycles_item_codes`) durante la carga.

**Dataset inicial GET 3**

- [ ] Guardar `backend/app/homework/seeds/get3_curriculum.json` con:
  - Perfil `GET_3`.
  - Unidades del booklet del Trimestre 1 (`GET3-U1`, `GET3-U5`, `GET3-U2`, `GET3-U4`).
  - Los 4 módulos Bridging (`GET3-BM1` a `GET3-BM4`).
  - Sus `common_traps`, `scaffolding_rules`, `few_shot_examples` y `recycles_item_codes`.

- [ ] Completar ítems adicionales de Units 3, 6, 7 y 8 del booklet si el piloto se extiende más allá del Trimestre 1.

**Comando CLI idempotente**

- [ ] Implementar comando:

  `python -m app.homework.seeds.loader --file <ruta.json>`

- [ ] Implementar lógica upsert por `code`.
- [ ] Escribir test de idempotencia (ejecutar dos veces el seed mantiene exactamente el mismo número de filas y actualiza `version` solo si hubo cambios).

### Criterios de aceptación

- Ejecutar el seed en una base de datos limpia puebla todo el currículo de GET 3 sin errores.
- Re-ejecutarlo no duplica registros ni rompe referencias de `WeeklyClassLog` existentes.

---

## TAREA 1.3. API REST de Catálogo Curricular, Bandas Privadas y Parte Semanal

**Identificador:** `HW-BE-02`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-01`.

### Subtareas

**Endpoints de catálogo curricular**

- [ ] `GET /api/v1/homework/curriculum/profiles`
  - Lista perfiles disponibles.

- [ ] `GET /api/v1/homework/curriculum/profiles/{profile_id}/tree`
  - Árbol completo ordenado: unidades → ítems.
  - Indica en qué semanas previas se marcaron para un `course_id` opcional.

**Endpoint privado de bandas de aprendizaje**

- [ ] `PATCH /api/v1/homework/courses/{course_id}/enrollments/{student_id}/band`
  - Actualiza `support | core | plus`.

- [ ] `GET /api/v1/homework/courses/{course_id}/roster`
  - Lista alumnos del curso con su `learning_band` solo para `ADMIN` y `TEACHER` asignado.

**Endpoints de partes semanales (`WeeklyClassLog`)**

- [ ] `POST /api/v1/homework/weekly-logs`
  - Crea borrador semanal.

- [ ] `GET /api/v1/homework/weekly-logs?course_id={id}`
  - Historial semanal del curso.

- [ ] `GET /api/v1/homework/weekly-logs/{log_id}` y `PATCH /api/v1/homework/weekly-logs/{log_id}`
  - Edición de ítems y notas mientras esté en borrador o actualización controlada.

- [ ] `POST /api/v1/homework/weekly-logs/{log_id}/publish`
  - Valida ≥ 1 ítem seleccionado.
  - Cambia estado a `published`.
  - Registra `published_at`.
  - Deja hook preparado para disparo Celery en `HW-BE-03`.

**Autorización y pruebas**

- [ ] Aplicar `get_current_user` y `require_role` validando titularidad docente del curso.
- [ ] Verificar con tests pytest que un usuario `STUDENT` recibe `403 Forbidden` en todos estos endpoints y que `learning_band` jamás aparece en respuestas de perfil/matrícula del alumno.
- [ ] Validar errores `401`, `403`, `404` y `409` (semana duplicada o publicación sin ítems).

### Criterios de aceptación

Un profesor asignado puede consultar el árbol de GET 3, ajustar bandas privadas y publicar el parte semanal vía API con cobertura completa de tests de autorización.

---

## TAREA 1.4. Vista Docente: "Visto esta semana" y Gestión Privada de Bandas

**Identificador:** `HW-FE-01`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-02`, `FE-01` (Auth Frontend).

### Subtareas

**Estructura frontend compartida**

- [ ] Crear `frontend/src/features/homework/` con `types/`, `api/`, `components/` y `pages/`.
- [ ] Añadir entrada de navegación "Deberes IA" en el layout docente/admin existente junto a Writings.
- [ ] Definir tipos TypeScript estrictos sincronizados con los esquemas Pydantic de `HW-BE-02`.

**Checklist semanal (`WeeklyLogChecklistPage.tsx`)**

- [ ] Implementar selector de curso y semana (lunes de la semana activa).
- [ ] Renderizar árbol colapsable por pestañas o badges (Libro / Booklet, Bridging, Phonics) con checkboxes rápidos y buscador instantáneo.
- [ ] Mostrar etiqueta discreta "Ya visto en semana X" en los ítems cubiertos anteriormente.
- [ ] Añadir campo opcional "Foco o error frecuente de esta semana" (`teacher_notes`).
- [ ] Implementar botones "Guardar borrador" y "Publicar deberes de la semana" con modal de confirmación resumen.

**Gestión privada de bandas (`CourseBandsDrawer.tsx`)**

- [ ] Permitir cambiar la banda (`Support / Core / Plus`) de cada alumno del curso con guardado optimista.
- [ ] Mostrar aviso visual explícito: "Uso interno docente: esta banda nunca es visible para alumnos ni familias".

**Estados de UI**

- [ ] Implementar estados `Loading`, `Empty`, `Error` y `Success` con manejo de errores de validación del backend.

### Criterios de aceptación

Un docente puede marcar los contenidos trabajados y publicar la semana en menos de 60 segundos desde la misma interfaz web del corrector de Writings.

---

# FASE 2. MOTOR IA (ai_service), ARQUETIPOS CERRADOS Y CALIBRACIÓN (IA FIRST)

**Objetivo:** Construir, blindar y validar con docentes el generador de ejercicios antes de invertir tiempo en la interfaz del alumno.

## TAREA 2.1. Contratos Pydantic de Arquetipos Cerrados

**Identificador:** `HW-AI-01`  
**Prioridad:** Must Have  
**Dependencias:** `AI-01` (Servicio independiente ai_service).

### Subtareas

**Esquemas de ejercicios (`ai_service/schemas/homework.py`)**

- [ ] Implementar `BaseExercise`:
  - `exercise_id`.
  - `curriculum_item_code`.
  - `difficulty_band`.
  - `prompt`.
  - `hint`.
  - `positive_feedback`.
  - `audio_text`.

- [ ] Implementar unión discriminada `ExerciseUnion` con los 7 arquetipos cerrados:

1. **`MultipleChoiceExercise` (`multiple_choice`)**
   - 2–4 opciones + `correct_option_index`.

2. **`DialogueResponseExercise` (`dialogue_response`)**
   - Formato Movers Part 2 con `speaker_name`, `speaker_line`, 2–3 opciones con distractores gramaticales + índice correcto.

3. **`FillBlankBankExercise` (`fill_blank_bank`)**
   - `sentence_template`, `word_bank`, `accepted_answers`, `allow_free_typing`.

4. **`WordUnscrambleExercise` (`word_unscramble`)**
   - `scrambled_tokens` + `accepted_sentences`.

5. **`BucketSortExercise` (`bucket_sort`)**
   - `bucket_a_label`, `bucket_b_label`, 3–6 ítems con `correct_bucket` (`A | B`).

6. **`ShortTextClozeExercise` (`short_text_cloze`)**
   - Texto factual o historia breve con marcadores `[1]..[n]` y lista de gaps:
     - Con opciones = Movers Part 4.
     - Sin opciones, 1–3 palabras = Movers Part 5.

7. **`PhonicsSoundMatchExercise` (`phonics_sound_match`)**
   - `target_phoneme`, `audio_asset_key`, opciones e índice correcto (listo para GET 1–2).

- [ ] Implementar validadores `@model_validator` estrictos (p. ej., `correct_option_index < len(options)`, sin opciones duplicadas, todos los marcadores `[i]` del `ShortTextCloze` existen en gaps, `accepted_answers` no vacío).

**Contratos de entrada y salida**

- [ ] Definir `HomeworkGenerationRequest`:
  - Perfil del nivel.
  - `pack_type: daily | friday_quiz`.
  - `difficulty_band`.
  - Lista de `weekly_items` con sus trampas/few-shot/scaffolding.
  - Lista de `srs_review_items`.
  - `teacher_notes`.
  - `previous_prompts_to_avoid`.
  - `exercise_count`.

- [ ] Definir `HomeworkPackOutput`:
  - `pack_title`.
  - `estimated_minutes`.
  - `exercises`.
  - `model_used`.
  - `prompt_version`.
  - `token_usage`.

- [ ] Replicar los contratos exactos en:
  - `backend/app/homework/schemas.py`.
  - `frontend/src/features/homework/types/exercises.ts`.

### Criterios de aceptación

Cualquier salida malformada, fuera de rango o incoherente es rechazada automáticamente por Pydantic antes de salir de `ai_service`.

---

## TAREA 2.2. Grafo `homework_generator_graph` con Guardrails Pedagógicos

**Identificador:** `HW-AI-02`  
**Prioridad:** Must Have  
**Dependencias:** `HW-AI-01`, `BE-14` (Control de gasto).

### Subtareas

**Arquitectura del grafo LangGraph (`ai_service/graphs/homework_generator/`)**

- [ ] Definir `HomeworkGraphState`:
  - `request`.
  - Prompt ensamblado.
  - Borrador generado.
  - Errores de validación.
  - Contador de reintentos.
  - Output final.
  - Métricas de tokens y latencia.

- [ ] Nodo 1 (`prepare_syllabus_context`):
  - Construye un prompt versionado (`PROMPT_VERSION = "hw_gen_v1.0"`).
  - Inyecta exclusivamente los `weekly_items`, `srs_review_items`, `common_traps`, `scaffolding_rules` de la banda solicitada y `few_shot_examples`.
  - Exige inglés británico y prohíbe vocabulario/gramática no vistos.

- [ ] Nodo 2 (`generate_pack`):
  - Invoca al LLM con Structured Outputs (`HomeworkPackOutput`).
  - Respeta la mezcla pedagógica:

  **Pack diario:**
  - ~70 % foco semanal + ~30 % SRS/reciclaje (`recycles_item_codes`).
  - 6–8 ejercicios (~5–10 min).

  **Mini-Quiz del viernes:**
  - 8–10 ejercicios cubriendo todos los `weekly_items` con distribución equilibrada.

- [ ] Nodo 3 (`deterministic_validator`):
  - Verifica sin LLM que todos los `curriculum_item_code` existan en el request.
  - Los arquetipos pertenezcan a `allowed_archetypes` del perfil.
  - No haya preguntas duplicadas respecto a `previous_prompts_to_avoid`.
  - Se respete la longitud máxima según edad.

- [ ] Nodo 4 (`pedagogical_guardrail`):
  - Valida seguridad infantil.
  - Tono positivo.
  - Ausencia de trampas mal aplicadas (p. ej., nunca confundir `mustn't` con `don't have to`, respetar Movers Part 5 de 1–3 palabras).
  - Correcta diferenciación `support | core | plus`.

- [ ] Configurar ciclo de reintentos (máximo 2 reintentos con retroalimentación del error al generador).

**Endpoint interno y observabilidad**

- [ ] Exponer `POST /internal/homework/generate` protegido con autenticación entre servicios.
- [ ] Garantizar configuración Zero Data Retention (ZDR) y cero PII en logs/prompts.
- [ ] Devolver `token_usage` (`input_tokens`, `output_tokens`, `estimated_cost_eur`) para trazabilidad en `BE-14`.

### Criterios de aceptación

El endpoint genera un pack JSON válido, seguro y fiel al temario en < 12 segundos, pasando validaciones deterministas y registrando versión de prompt y coste.

---

## TAREA 2.3. Benchmark Pedagógico de Ejercicios con Docentes

**Identificador:** `HW-QA-01`  
**Prioridad:** Must Have  
**Dependencias:** `HW-DATA-01`, `HW-AI-02`.

### Subtareas

**Generación de lote de calibración**

- [ ] Crear script CLI `ai_service/evals/run_homework_benchmark.py` que genere packs para 3 semanas reales de GET 3:

| Semana | Contenido |
|---|---|
| Semana A | GET3-U2 + GET3-BM1 (Shop Talk: peticiones, ofertas, números 100–1.000) |
| Semana B | GET3-U4 + GET3-BM2 (Jobs and Duties: have to, mustn't vs don't have to, Why/Because, médico) |
| Semana C | GET3-BM4 (Story Time: verbos regulares/irregulares, conectores, Movers Part 5) |

- [ ] Generar cada semana en las 3 bandas (`support`, `core`, `plus`) y exportar a un HTML/Markdown legible para revisión rápida del equipo docente.

**Criterios de calidad y regresión**

- [ ] Revisar el lote con las profesoras de GET 3 y medir:
  - Tasa de ejercicios aprobables sin edición (objetivo ≥ 90 %).
  - Tasa de errores pedagógicos/fuera de nivel (objetivo < 5 %).
  - Coste medio por pack.

- [ ] Ajustar prompts y `few_shot_examples` en función del feedback docente.
- [ ] Congelar batería de tests de regresión automatizados para futuras versiones de prompt.

### Criterios de aceptación

El equipo docente aprueba la calidad y diferenciación de las 3 bandas sobre las 3 semanas de prueba antes de construir el player infantil.

---

# FASE 3. MOTOR DETERMINISTA, ENLACES SEMANALES Y PLAYER DEL ALUMNO (MVP VERTICAL)

**Objetivo:** Completar el primer recorrido vertical utilizable por un alumno de GET 3: abrir su enlace semanal, completar sus 5–10 minutos diarios con corrección instantánea y recibir estrellas/racha.

## TAREA 3.1. Persistencia de Packs, Worker Celery y Enlaces Semanales

**Identificador:** `HW-BE-03`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-02`, `HW-AI-02`, `BE-10` (Celery/Redis).

### Subtareas

**Modelos de asignación y acceso**

- [ ] Crear `HomeworkPack`:
  - `student_id` (FK).
  - `weekly_log_id` (FK).
  - `pack_type` (`daily | friday_quiz | phonics`).
  - `day_index` (1–5).
  - `target_date` (Date).
  - `band_snapshot`.
  - `exercises_json` (JSONB).
  - `prompt_version`.
  - `model_used`.
  - `status` (`pending | ready | in_progress | completed | failed`).
  - `completed_at`.

- [ ] Crear `WeeklyAccessToken`:
  - `student_id` (FK).
  - `weekly_log_id` (FK).
  - `token_hash` (unique, SHA-256).
  - `expires_at` (7–10 días).
  - `revoked_at` (nullable).
  - `last_used_at`.

- [ ] Crear migración Alembic.

**Procesamiento asíncrono e idempotencia**

- [ ] Implementar cliente HTTP interno `backend/app/homework/ai_client.py` hacia `ai_service` con timeout y manejo de errores.

- [ ] Implementar tarea Celery `generate_initial_weekly_packs(weekly_log_id)` disparada al publicar `WeeklyClassLog`:
  - Crea los `WeeklyAccessToken` para todos los alumnos activos del curso.
  - Genera el pack del Día 1 para cada alumno (reutilizando generación por banda cuando no existan ítems SRS diferenciados para optimizar costes ~60 %, y personalizando cuando haya SRS).
  - Garantiza idempotencia estricta (clave por `weekly_log_id + student_id + day_index`) para evitar packs duplicados.

- [ ] Implementar fallback controlado: si un alumno entra un día cuyo pack aún no fue pregenerado nocturnamente, encola/genera el pack sin romper la experiencia.

**Endpoint de carga de sesión del alumno**

- [ ] Implementar:
  - `GET /api/v1/homework/session/{token}`.
  - Equivalente autenticado JWT: `GET /api/v1/homework/my-session` para adolescentes.

- [ ] Regla de seguridad crítica: crear serializer `StudentExercisePublicSchema` que elimine:
  - `correct_option_index`.
  - `accepted_answers`.
  - `accepted_sentences`.
  - `correct_bucket`.
  - Soluciones de gaps.

- [ ] Incluir en la respuesta:
  - Nombre de pila del alumno.
  - Progreso semanal (L–V).
  - Estado de gamificación (racha, estrellas, insignias).
  - Pack activo del día.

### Criterios de aceptación

- Al publicar una semana, Celery crea los tokens y packs del Día 1 sin bloquear la API y sin duplicados.
- Inspeccionar la respuesta HTTP desde el navegador nunca revela las respuestas correctas ni la `learning_band`.

---

## TAREA 3.2. Evaluador Determinista de Respuestas y Gamificación por Constancia

**Identificador:** `HW-BE-04`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-03`.

### Subtareas

**Modelos de auditoría y gamificación**

- [ ] Crear `HomeworkAttempt`:
  - `pack_id` (FK).
  - `exercise_id` (str).
  - `curriculum_item_id` (FK).
  - `student_answer_json` (JSONB).
  - `is_correct` (bool).
  - `attempt_number` (1 o 2).
  - `response_time_ms` (int).
  - `created_at`.

- [ ] Crear `StudentGamificationStats`:
  - `student_id` (PK/FK).
  - `current_streak` (int).
  - `longest_streak` (int).
  - `total_stars` (int).
  - `badges_json` (JSONB).
  - `last_practice_date` (Date).

- [ ] Crear migración Alembic.

**Evaluador determinista (`ExerciseGraderService`)**

- [ ] Implementar corrección en Python puro (0 llamadas LLM, < 100 ms) para los 7 arquetipos.

**Normalización de texto:**

- Minúsculas.
- Espacios extra.
- Signos de puntuación finales.
- Equivalencias de contracciones británicas:
  - `don't` ↔ `do not`.
  - `mustn't` ↔ `must not`.
  - `it's got` ↔ `it has got`.
  - `I've got` ↔ `I have got`.

- [ ] Evaluación por ítem en `bucket_sort` y por hueco en `short_text_cloze` (verificando límite de 1–3 palabras cuando corresponda).

**Implementar regla de 2 intentos en packs diarios**

- Fallo en intento 1:
  - Devuelve `is_correct: false`.
  - `allow_retry: true`.
  - Hint pedagógica (sin desvelar aún la respuesta).

- Fallo en intento 2:
  - Devuelve `is_correct: false`.
  - `allow_retry: false`.
  - `correct_answer` y mensaje de ánimo.

- En `friday_quiz` → 1 solo intento sin pista previa.

**Motor de gamificación centrado en el esfuerzo**

- [ ] Otorgar estrellas por completar ejercicios y terminar la sesión diaria (recompensando terminar y persistir tras un error, nunca penalizando con "vidas perdidas").
- [ ] Actualizar `current_streak` y `longest_streak` evitando romper rachas en fin de semana (solo cuentan días lectivos configurables).
- [ ] Desbloquear insignias de constancia:
  - "Primer paso".
  - "3 días seguidos".
  - "Semana completa".
  - "Sin rendirse" (acertar al segundo intento con pista).
  - "Campeón del viernes".

**Endpoint de respuesta y tests**

- [ ] Implementar:
  - `POST /api/v1/homework/session/{token}/answer`.
  - Versión JWT: `POST /api/v1/homework/my-session/answer`.

- [ ] Tests unitarios de normalización, los 7 arquetipos, 2 intentos, cierre de pack y cálculo de rachas/insignias.

### Criterios de aceptación

Todas las respuestas se evalúan de forma determinista en < 100 ms sin coste de IA, registran cada intento en PostgreSQL y actualizan rachas e insignias al finalizar el pack.

---

## TAREA 3.3. Interfaz del Alumno (`HomeworkPlayerPage`)

**Identificador:** `HW-FE-02`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-04`.

### Subtareas

**Rutas y adaptación visual por edad**

- [ ] Crear:
  - Ruta pública con token `/hw/:token` (acceso directo para GET 1–4 desde móvil/tablet de padres).
  - Ruta autenticada `/student/homework` (para adolescentes).

- [ ] Diseñar tema visual adaptable según `age_min/age_max` del perfil:
  - Botones grandes táctiles y tono lúdico para Primaria.
  - Estética limpia y sobria para Adolescentes.

- [ ] Mostrar pantalla de bienvenida semanal:
  - Días completados L–V.
  - Racha actual.
  - Botón grande "Empezar mis 10 minutos de hoy".

**Componentes interactivos de arquetipos (cero chat libre)**

- [ ] `MultipleChoiceCard.tsx`: pregunta + tarjetas grandes clicables.
- [ ] `DialogueResponseCard.tsx`: burbuja de diálogo del personaje (Shopkeeper / Doctor / Friend) + selección de respuesta funcional.
- [ ] `FillBlankBankCard.tsx`: frase con hueco resaltado + banco de fichas tocables (y campo de texto corto controlado solo si `allow_free_typing=true` en banda plus).
- [ ] `WordUnscrambleCard.tsx`: tocar fichas para montar la frase en orden (sin depender de drag-and-drop difícil en móvil).
- [ ] `BucketSortCard.tsx`: clasificar tarjetas pulsando Caja A o Caja B (ej. Not Allowed vs Not Necessary).
- [ ] `ShortTextClozeCard.tsx`: lectura breve con huecos numerados interactivos (selector desplegable/chips para Part 4 o caja corta 1–3 palabras para Part 5).

**Feedback, refuerzo y control de sesión**

- [ ] Mostrar barra de progreso superior (p. ej. 3 / 7), pista visual amable tras primer fallo y celebración breve al completar el pack con resumen de estrellas, racha e insignia nueva.
- [ ] Al terminar el pack del día, mostrar pantalla clara "¡Misión de hoy completada! Vuelve mañana para otros 10 minutos" (evitando sesiones excesivamente largas en menores).
- [ ] Probar usabilidad en viewport móvil (375px), tablet (768px) y escritorio.

### Criterios de aceptación

Un alumno de 8–10 años (GET 3) completa una tanda diaria completa en móvil o tablet sin ayuda técnica, sin posibilidad de abrir chat libre y con feedback claro en cada paso.

---

# FASE 4. REPETICIÓN ESPACIADA (SRS), MINI-QUIZ DEL VIERNES, FAMILIAS Y ALERTAS

**Objetivo:** Activar la personalización inteligente basada en fallos, cerrar la semana con el Mini-Quiz del viernes, generar el informe en castellano para las familias y dotar al profesor de alertas y Vista Espejo.

## TAREA 4.1. Motor de Repetición Espaciada (SRS) y Mini-Quiz del Viernes

**Identificador:** `HW-BE-05`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-04`.

### Subtareas

**Modelo de dominio por concepto**

- [ ] Crear `StudentConceptMastery`:
  - `student_id` (FK).
  - `curriculum_item_id` (FK).
  - `mastery_score` (float 0–100).
  - `consecutive_correct` (int).
  - `total_attempts` (int).
  - `total_errors` (int).
  - `interval_days` (int).
  - `next_review_at` (DateTime).
  - `last_practiced_at`.

- [ ] Restricción única `(student_id, curriculum_item_id)` y migración Alembic.

**Algoritmo determinista Leitner / SM-2 simplificado**

- [ ] Actualizar `StudentConceptMastery` automáticamente en cada `HomeworkAttempt`:

| Resultado | Actualización |
|---|---|
| Acierto al 1º intento | Sube `mastery_score`, incrementa `consecutive_correct`, avanza `interval_days` (1 → 3 → 7 → 14 → 30) |
| Acierto al 2º intento (con pista) | Mantenimiento neutro, `interval_days = 2` |
| Fallo definitivo | Baja `mastery_score`, reinicia `consecutive_correct = 0`, fija `interval_days = 1` (reaparece en la tanda de mañana) |

- [ ] Crear `SRSSelectorService.get_review_items(student_id, weekly_item_ids, limit=3)`:
  - Selecciona primero ítems vencidos (`next_review_at <= hoy`) con menor `mastery_score`.
  - Como respaldo incluye 1 ítem de `recycles_item_codes` para la apertura de recuerdo.

**Mini-Quiz del viernes (`pack_type = friday_quiz`)**

- [ ] Implementar generación y cierre específico del Mini-Quiz del viernes (8–10 preguntas sin pista, cubriendo todos los ítems del `WeeklyClassLog`).
- [ ] Calcular resultado estructurado al finalizar:
  - Puntuación total.
  - Lista `lo_que_dominas` (ítems con ≥ 80 % de acierto en la semana/quiz).
  - Lista `lo_que_repasar` (ítems con < 80 %).

- [ ] Tests unitarios del cálculo SRS y de la clasificación del Mini-Quiz.

### Criterios de aceptación

- Un error cometido el martes provoca automáticamente la inclusión de ese ítem en la tanda del miércoles.
- Al terminar el Mini-Quiz del viernes, alumno, profesor y resumen familiar disponen del desglose exacto de "lo que dominas / lo que repasar".

---

## TAREA 4.2. Grafo de Resumen Semanal para Familias (`family_summary_graph`)

**Identificador:** `HW-AI-03`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-05`, `HW-AI-01`.

### Subtareas

**Contratos anonimizados**

- [ ] Definir `FamilySummaryRequest` en `ai_service/schemas/homework.py`:
  - `student_first_name` (solo primer nombre, sin apellidos ni email).
  - `level_name`.
  - `week_label`.
  - `days_practiced`.
  - `total_minutes`.
  - `current_streak`.
  - `topics_covered`.
  - `friday_quiz_score` (nullable si no lo hizo).
  - `mastered_topics`.
  - `review_topics`.
  - `common_traps_hit`.
  - `language: "es"`.

- [ ] Definir `FamilySummaryOutput` con 4 bloques estructurados en castellano:

  1. `what_we_worked_on`: resumen claro y sin jerga lingüística de lo visto esta semana.
  2. `effort_and_consistency`: reconocimiento empático del hábito (o invitación amable sin culpa si practicó 0–1 días).
  3. `strengths_and_next_steps`: qué domina ya y qué seguiremos reforzando automáticamente la próxima semana.
  4. `home_tip_2min`: una micro-actividad concreta de 2 minutos para padres.

  Ejemplo: "En la cena, pregúntale dos cosas que mustn't hacer en casa y dos que doesn't have to hacer el sábado".

**Grafo LangGraph y validación**

- [ ] Implementar `ai_service/graphs/family_summary/` con prompt versionado (`PROMPT_VERSION = "fam_sum_v1.0"`).
- [ ] Validar longitud máxima (lectura móvil en < 40 segundos), tono positivo en castellano y coherencia estricta con los datos recibidos (no inventar temas ni notas).
- [ ] Exponer `POST /internal/homework/family-summary` y reportar `token_usage` para `BE-14`.

### Criterios de aceptación

El grafo genera informes semanales en castellano claros, cálidos y 100 % fieles a la actividad real del alumno, incluso en casos extremos (0 días practicados o 5/5 perfectos).

---

## TAREA 4.3. Automatización (Celery Beat), Alertas Docentes y Entrega a Familias

**Identificador:** `HW-BE-06`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-05`, `HW-AI-03`.

### Subtareas

**Modelos de alertas e informes familiares**

- [ ] Crear `TeacherAlert`:
  - `course_id` (FK).
  - `weekly_log_id` (FK).
  - `student_id` (FK nullable para alertas grupales).
  - `curriculum_item_id` (FK nullable).
  - `alert_type` (`inactive_student | high_error_student | high_error_group`).
  - `severity` (`warning | high`).
  - `message`.
  - `payload_json`.
  - `resolved_at`.
  - `resolved_by`.

- [ ] Crear `WeeklyFamilySummary`:
  - `student_id` (FK).
  - `weekly_log_id` (FK).
  - `summary_json` (JSONB).
  - `share_token_hash` (unique).
  - `status` (`draft | approved | sent`).
  - `teacher_edited_json` (nullable, preservando original IA inmutable).
  - `sent_at`.
  - `opened_at`.
  - `open_count`.

- [ ] Crear migración Alembic.

**Tareas programadas con Celery Beat**

- [ ] Configurar `celery-beat` en el módulo de workers (zona horaria `Europe/Madrid`).

- [ ] Job nocturno (03:00, mar–vie):
  - Pregenera el pack diario del día siguiente para alumnos activos incorporando su estado SRS actualizado.
  - El viernes genera `friday_quiz`.

- [ ] Job de alertas (miércoles 20:00 y sábado 10:00):
  - Crea `inactive_student` si un alumno lleva 0 días practicados el miércoles (o < 2 días al cerrar la semana).
  - Crea `high_error_student` si falla > 60 % en un `CurriculumItem` (con mínimo 3 intentos).
  - Crea `high_error_group` si > 40 % de la clase falla el mismo `CurriculumItem` (muy útil para repasar en la próxima clase presencial).

- [ ] Job de resúmenes familiares (domingo 11:00):
  - Invoca `family_summary_graph` para cada alumno del `WeeklyClassLog` activo.
  - Guarda el informe en estado `draft` o `sent` según configuración del curso (`auto_send_family_summary`, por defecto false durante el piloto para revisión docente).

**Endpoints de alertas, resúmenes y entrega**

- [ ] `GET /api/v1/homework/courses/{course_id}/dashboard?weekly_log_id={id}`
  - Matriz semanal alumno × días L–V + Quiz + alertas.

- [ ] `GET /api/v1/homework/courses/{course_id}/students/{student_id}/mirror?weekly_log_id={id}`
  - Vista Espejo: devuelve packs completos, cada ejercicio, cada intento del alumno y su tabla SRS.

- [ ] `GET /api/v1/homework/alerts` y `PATCH /api/v1/homework/alerts/{id}/resolve`.

- [ ] `GET /api/v1/homework/family-summaries`.
- [ ] `PATCH /api/v1/homework/family-summaries/{id}`.
- [ ] `POST /api/v1/homework/family-summaries/{id}/send` (envío por email SMTP + enlace público `/family-report/:token`).
- [ ] `GET /api/v1/homework/family-report/{share_token}` (incrementa `open_count` y fija `opened_at`).

### Criterios de aceptación

El ciclo semanal automático (nocturno SRS, alertas de mitad/fin de semana y resumen dominical) funciona de forma autónoma, idempotente y auditable.

---

## TAREA 4.4. Panel Docente de Seguimiento (Vista Espejo) e Informe Familiar Móvil

**Identificador:** `HW-FE-03`  
**Prioridad:** Must Have  
**Dependencias:** `HW-BE-06`.

### Subtareas

**Dashboard semanal del curso (`HomeworkCourseDashboardPage.tsx`)**

- [ ] Matriz clara por alumno:
  - Días practicados (checks L–J).
  - Mini-Quiz viernes (puntuación).
  - Racha.
  - Banda privada.
  - Botón "Copiar enlace semanal" (para pegar en Google Classroom/WhatsApp durante el piloto).
  - Badges de alerta.

- [ ] Sección superior de Alertas activas (individuales y grupales) con botón "Marcar como vista".

**Vista Espejo del alumno (`StudentMirrorDrawer.tsx`)**

- [ ] Al pulsar sobre un alumno, mostrar exactamente:
  - Los ejercicios de cada día.
  - Lo que respondió en intento 1 y 2.
  - Las pistas mostradas.
  - Los conceptos en rojo/ámbar/verde de su SRS.

**Gestión de resúmenes para familias (`FamilySummariesTab.tsx`)**

- [ ] Listar los resúmenes generados en castellano para la semana.
- [ ] Permitir editar texto antes de aprobar.
- [ ] Botón "Enviar por email".
- [ ] Botón "Copiar texto para WhatsApp".
- [ ] Estado "Abierto por la familia".

**Página pública móvil para padres (`FamilyReportPage.tsx`)**

- [ ] Ruta `/family-report/:token` optimizada para móvil con branding de Get Idiomas:
  - Resumen visual de días practicados.
  - Puntuación del Mini-Quiz.
  - Los 4 bloques claros en castellano.

### Criterios de aceptación

El profesor supervisa el grupo completo y revisa exactamente lo que ve cada niño desde la misma plataforma web, y los padres visualizan un informe atractivo en menos de 5 segundos desde su móvil.

---

# FASE 5. PRIVACIDAD DE MENORES, MÉTRICAS DE PILOTO Y DESPLIEGUE (HETZNER)

**Objetivo:** Blindar el cumplimiento RGPD con menores, medir el impacto real del piloto de GET 3 (adopción y coste) y desplegar en producción sin afectar al corrector de Writings.

## TAREA 5.1. Auditoría de Privacidad con Menores y Seguridad

**Identificador:** `HW-SEC-01`  
**Prioridad:** Must Have (bloqueante antes de abrir a familias reales)  
**Dependencias:** `SEC-01`, `HW-BE-06`.

### Subtareas

**Protección de menores (< 14 años)**

- [ ] Validar consentimiento parental registrado antes de emitir `WeeklyAccessToken` o enviar `WeeklyFamilySummary`.
- [ ] Verificar mediante tests automatizados que ninguna llamada a `ai_service`, ningún log y ninguna URL contiene apellidos, email ni DNI del menor.
- [ ] Confirmar que `WeeklyAccessToken` almacena solo `token_hash` en BD, caduca automáticamente a los 10 días y puede revocarse al instante desde el panel docente/admin.

**Seguridad funcional y de permisos**

- [ ] Añadir rate-limiting en:
  - `/api/v1/homework/session/{token}`.
  - `/api/v1/homework/family-report/{token}`.

- [ ] Verificar ausencia total de inputs de chat libre y sanitización estricta de campos `fill_blank_bank` / `short_text_cloze` en banda plus.
- [ ] Verificar que `learning_band` nunca se filtra en respuestas públicas ni de rol `STUDENT`.

### Criterios de aceptación

Todos los controles RGPD/menores y tests de seguridad pasan sin vulnerabilidades críticas ni fugas de PII o bandas privadas.

---

## TAREA 5.2. Control de Costes (BE-14) y Panel de Métricas del Piloto

**Identificador:** `HW-BE-07`  
**Prioridad:** Must Have  
**Dependencias:** `BE-14`, `HW-BE-06`.

### Subtareas

**Trazabilidad financiera de IA**

- [ ] Registrar cada llamada a `homework_generator_graph` y `family_summary_graph` en la tabla de consumo de `BE-14`, etiquetada bajo `agent_type = "homework"`.
- [ ] Calcular coste real por alumno activo/mes y disparar alertas si supera el presupuesto configurado.

**Métricas de éxito del piloto GET 3**

- [ ] Endpoint `GET /api/v1/homework/analytics/pilot?course_id={id}` con KPIs clave:

  - % de alumnos que practican ≥ 3 días/semana.
  - Duración media real por sesión (objetivo: 5–10 min).
  - Tasa de finalización del Mini-Quiz del viernes.
  - Tasa de apertura del resumen semanal por las familias (`opened_at != null`).
  - Top 5 `CurriculumItem` con mayor tasa de error del trimestre.

- [ ] Integrar bloque visual de KPIs en el dashboard de administración/dirección.

### Criterios de aceptación

Dirección académica dispone de datos objetivos de uso, lectura familiar y coste por alumno al terminar el trimestre piloto para decidir el despliegue a GET 1–6 y Teens.

---

## TAREA 5.3. Despliegue en Hetzner (`celery-beat`) y CI/CD

**Identificador:** `HW-OPS-01`  
**Prioridad:** Must Have  
**Dependencias:** `OPS-01`, `HW-SEC-01`.

### Subtareas

**Infraestructura Docker en Hetzner**

- [ ] Añadir servicio `celery-beat` al `docker-compose.prod.yml` del Servidor 2 (AI & Workers) apuntando a Redis por la red privada (`10.0.0.x`).
- [ ] Verificar persistencia del schedule y monitorización de salud del worker y beat.

**Pipeline y puesta en marcha**

- [ ] Incorporar tests de `backend/app/homework` y `ai_service/graphs/homework_*` al workflow de GitHub Actions.
- [ ] Ejecutar migraciones Alembic y seed de GET 3 en Staging.
- [ ] Realizar smoke test completo del ciclo semanal (publicar → responder → SRS → Mini-Quiz → informe familiar).
- [ ] Documentar guía rápida de 1 página para docentes ("Cómo publicar tus deberes en 1 minuto") y mensaje de bienvenida para familias del piloto GET 3.

### Criterios de aceptación

El módulo de Deberes Inteligentes opera en Staging y Producción en Hetzner sin afectar el rendimiento del corrector de Writings.

---

# FASE 6. ESCALADO MULTI-NIVEL Y PHONICS CON AUDIO (POST-PILOTO GET 3)

**Objetivo:** Escalar sin picar datos a mano al resto de niveles (GET 1–6 y Adolescentes) y habilitar el audio de Jolly Phonics para los más pequeños.

## TAREA 6.1. Ingesta Curricular Asistida por IA (`curriculum_ingestion_graph`)

**Identificador:** `HW-AI-04`  
**Prioridad:** Should Have (post-piloto)  
**Dependencias:** `HW-DATA-01`, `BE-08`.

### Subtareas

- [ ] Crear grafo `curriculum_ingestion_graph` en `ai_service` que reciba el texto extraído de un PDF/DOCX (booklet, planificación o Bridging) y devuelva un JSON borrador conforme a `CurriculumSeedSchema`.
- [ ] Implementar endpoint `POST /api/v1/homework/curriculum/import-draft` (solo ADMIN) y pantalla de revisión/edición antes de confirmar la carga en PostgreSQL.
- [ ] Validar carga de un segundo nivel real (ej. GET 4 o GET 1) en menos de 30 minutos de revisión humana.

### Criterios de aceptación

Coordinación académica puede dar de alta un nuevo nivel completo subiendo sus materiales y revisando el borrador sin depender de programación.

---

## TAREA 6.2. Audio TTS Cacheado y Phonics para Pequeños (GET 1–2)

**Identificador:** `HW-AI-05`  
**Prioridad:** Should Have (obligatorio al ampliar a GET 1–2)  
**Dependencias:** `BE-08` (S3/Hetzner Object Storage), `HW-FE-02`.

### Subtareas

- [ ] Implementar `AudioAssetService`:
  - Calcula hash SHA-256 de (texto, acento_UK, velocidad_infantil).
  - Si existe en S3/Hetzner Object Storage devuelve URL firmada temporal.
  - Si no, genera MP3 vía TTS y lo cachea para no pagar dos veces el mismo audio.

- [ ] Habilitar subida manual de audios grabados por profesoras para los 42 fonemas puros de Jolly Phonics (evitando que el TTS pronuncie el nombre de la letra en lugar del sonido puro /s/).

- [ ] Implementar `PhonicsSoundMatchCard.tsx` en el player infantil:
  - Botón grande de altavoz.
  - Selección visual de grafema/palabra.
  - Reproducir audio opcional en ejercicios de listening (números y diálogos).

### Criterios de aceptación

Los niños de GET 1–2 pueden practicar sonidos de Jolly Phonics con audio claro, instantáneo y cacheado en S3 privado.

---

# 4. DEFINITION OF DONE (DoD)

Una tarea no pasa a Completada hasta cumplir todas las casillas aplicables:

## Backend

- [ ] Modelos, restricciones e índices implementados + migración Alembic probada (`upgrade` y `downgrade`).
- [ ] Schemas Pydantic v2 separados (nunca filtrar soluciones ni `learning_band` al alumno).
- [ ] Autorización RBAC y titularidad verificada (`401/403/404/409`).
- [ ] Tests unitarios e integración con pytest en verde (incluyendo idempotencia en tareas Celery).

## Frontend

- [ ] Tipos TypeScript alineados con Pydantic.
- [ ] Estados `Loading`, `Empty`, `Error` y `Success` cubiertos.
- [ ] Responsive verificado en móvil (375px), tablet (768px) y desktop.
- [ ] Permisos visuales aplicados por rol.

## Inteligencia Artificial (`ai_service`)

- [ ] Prompt versionado y contrato de entrada/salida validado con Pydantic.
- [ ] Validación determinista + guardrail pedagógico + máximo 2 reintentos configurados.
- [ ] Cero PII en prompts/logs y ZDR activo; coste registrado para `BE-14`.
- [ ] Casos de regresión ejecutados y aprobados.

## Calidad y Seguridad

- [ ] Sin secretos en el repositorio.
- [ ] Sin chat libre con menores.
- [ ] Documentación/Swagger actualizados.
