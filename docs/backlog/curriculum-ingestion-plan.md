# Plan de Implementación — Automatización Dual de Carga Curricular (CLI + Web)

**Versión:** 1.0  
**Estado:** Completado (Fases 1–5 implementadas y verificadas)  
**Relación:** Extensión del [Backlog de Deberes Inteligentes](homework-backlog.md)  
**Identificadores propuestos:** `HW-AI-04`, `HW-BE-07`, `HW-DATA-02`, `HW-FE-04`, `HW-QA-02`

---

## 1. Objetivo y Principio Arquitectónico

Automatizar la transformación de documentos reales de la academia (`.pdf` de *booklets* y módulos *bridging*, `.docx` de planificaciones/guías docentes y `.txt`/`.md`) en currículos estructurados y cargados en base de datos, habilitando **dos caminos complementarios** que comparten **un único motor**:

1. **Camino 1 — CLI para Equipo Técnico (`ingest_cli.py`):** convierte una carpeta de documentos en un archivo JSON validado (`backend/app/homework/seeds/<nivel>_curriculum.json`) versionable en Git, con validación `--dry-run` y carga opcional directa a la base de datos.
2. **Camino 2 — Panel Web para Dirección (`/curriculum`):** permite subir archivos desde el navegador, esperar el procesamiento asíncrono con IA, revisar/editar visualmente el árbol de unidades e ítems en un borrador y publicarlo en BD con un clic (además de importar/exportar JSON para mantenerse sincronizado con Git).

```mermaid
flowchart LR
    subgraph Entradas
        CLI["Camino 1: CLI Técnico<br/>(carpeta PDF/DOCX + flags)"]
        WEB["Camino 2: Web Dirección<br/>(/curriculum drag & drop)"]
    end

    subgraph Backend["Backend (FastAPI + Celery)"]
        API["Endpoints /api/v1/homework/curriculum/ingest*<br/>(solo ADMIN)"]
        JOB["Tabla CurriculumIngestionJob<br/>+ Celery worker"]
        LOADER["loader.py existente<br/>(CurriculumSeedSchema + upsert idempotente)"]
        DB[("PostgreSQL / SQLite<br/>profiles / units / items")]
    end

    subgraph AI["AI Service (FastAPI + LangGraph)"]
        EXT["DocumentExtractor<br/>(PDF pypdf, DOCX, TXT + detección escaneado)"]
        PII["PIISanitizer + ZDR<br/>(limpieza nombres reales de guías)"]
        GRAPH["curriculum_ingestor_graph<br/>(extract -> structure -> validate)"]
    end

    CLI -->|"HTTP interno / CLI"| EXT
    WEB -->|"multipart/form-data"| API
    API --> JOB
    JOB -->|"POST /internal/homework/curriculum/ingest"| EXT
    EXT --> PII --> GRAPH
    GRAPH -->|"JSON válido + warnings + token_usage"| JOB
    GRAPH -->|"JSON validado"| CLI
    CLI -->|"--load o loader.py"| LOADER
    JOB -->|"Revisión/edición web -> Publish"| LOADER
    LOADER --> DB
```

### Invariantes que se preservan
- **Contrato único:** ambos caminos producen exactamente `CurriculumSeedSchema` (`backend/app/homework/seeds/schema.py`, `schema_version = "1.0"`).
- **Carga segura e idempotente:** ambos persisten exclusivamente mediante `load_curriculum_seed()` (`backend/app/homework/seeds/loader.py`), que nunca borra unidades/ítems existentes, preserva UUIDs y sube `version` solo ante cambios reales.
- **Privacidad ZDR y PII:** las guías docentes reales (como la guía de *GET 3 Monday*) suelen contener nombres de alumnos reales. Todo texto extraído pasa por `PIISanitizer` y cabeceras `ZDR` antes de salir hacia Gemini/OpenAI, y los archivos temporales subidos en web se eliminan al finalizar la extracción.
- **Control de costes:** cada ingesta registra su consumo en `TokenUsageLog` bajo `operation_type = "curriculum_ingestion"`.

### Decisiones confirmadas
1. **PDFs escaneados (ligero y mínimo coste):** se utilizará exclusivamente `pypdf` (sin `pymupdf` ni Vision OCR). Si se detectan páginas con `< 30` caracteres extraídos, se informará claramente en `extraction_summary.suspected_scanned_pages` y en `warnings` para revisión manual.
2. **Modelo LLM dedicado para ingesta:** se añade `INGEST_LLM_MODEL_NAME` (por defecto `gemini-3-flash-preview`) en `ai_service`, independiente del modelo usado para deberes diarios.
3. **Retención cero de archivos temporales en web:** los archivos `.pdf`/`.docx` subidos vía `multipart/form-data` se almacenan solo temporalmente durante la ejecución del job de Celery y se eliminan automáticamente en un bloque `finally` al finalizar la extracción (tanto en éxito como en error).

---

## 2. Fase 1 (`HW-AI-04`) — Motor Compartido de Extracción y Generación Curricular (`ai_service`)

### 2.1. Dependencias y configuración nuevas
Añadir a `ai_service/requirements.txt` (y `ai_service/pyproject.toml`):
- `pypdf>=5.0.0` (extracción ligera de texto de PDFs digitales sin dependencias pesadas ni coste extra de Vision OCR).
- `python-docx>=1.1.2` (extracción estructurada de párrafos, títulos y tablas de `.docx`).

Añadir a `ai_service/app/core/config.py` y `ai_service/.env.example`:
- `INGEST_LLM_MODEL_NAME: str = "gemini-3-flash-preview"` (modelo dedicado para ingesta de booklets largos, desacoplado de `LLM_MODEL_NAME`).

### 2.2. Extractor de Documentos (`ai_service/app/core/document_extractor.py`)
- Entrada: lista de archivos `{ filename, content_base64, doc_role: "booklet" | "bridging" | "phonics" | "teacher_guide" | "syllabus" | "other" }`.
- Validaciones defensivas:
  - Extensiones permitidas: `.pdf`, `.docx`, `.txt`, `.md`.
  - Límites: máx. **15 MB por archivo**, máx. **10 archivos / 40 MB por solicitud**.
- Extracción:
  - **PDF:** extrae texto por página marcando `--- Page N ---`; detecta páginas con `< 30` caracteres como `suspected_scanned_pages` y emite advertencia explícita.
  - **DOCX:** extrae encabezados, párrafos y tablas en formato Markdown limpio (crucial para *marks charts*, listas de vocabulario y tablas de actividades).
  - **TXT/MD:** decodificación UTF-8 con fallback `latin-1`.
- **Sanitización PII obligatoria:** ejecuta `PIISanitizer.sanitize(..., force=True)` sobre todo texto extraído (especialmente `teacher_guide`) antes de pasarlo al LLM.

### 2.3. Esquemas y Pipeline LangGraph (`ai_service/app/graphs/curriculum_ingestor/`)
Archivos a crear:
- `ai_service/app/schemas/curriculum_ingest.py`:
  - `CurriculumIngestRequest`: metadatos del perfil (`code`, `name`, `age_min`, `age_max`, `cefr_level`, `session_minutes_target`, `exercises_per_daily_pack`, `exercises_per_friday_quiz`, `allowed_archetypes`, `tone_guidelines`), `existing_curriculum_json` *(opcional, para modo actualización preservando códigos existentes)*, `documents[]`, `additional_instructions`.
  - `CurriculumIngestResponse`: `seed_json` (compatible 1:1 con `CurriculumSeedSchema`), `extraction_summary` (archivos, páginas, páginas posiblemente escaneadas, PII redactado), `warnings[]` (puntos a revisar por coordinación), `token_usage` y `model_used`.
- `ai_service/app/graphs/curriculum_ingestor/`:
  - `state.py`, `prompts.py`, `guardrails.py`, `mock_generator.py`, `nodes.py`, `pipeline.py`.
- **Topología de 4 nodos (máx. 2 reintentos ante error de validación):**
  1. `extract_and_chunk_node`: extrae y sanitiza documentos; si el volumen total supera el umbral de contexto óptimo (ej. > 45.000 caracteres en un booklet completo), resume/indexa por unidad primero (estrategia *map-reduce* por unidad) para no perder vocabulario ni páginas.
  2. `generate_structure_node`: llama al LLM usando `settings.INGEST_LLM_MODEL_NAME` (por defecto `gemini-3-flash-preview`) con `ZDRClientManager` y salida JSON estricta para producir `units` e `items` completos (`target_content`, `common_traps`, `scaffolding_rules` con `support/core/plus`, `few_shot_examples`, `paired_unit_code`, `recycles_item_codes`). Si `existing_curriculum_json` fue enviado, instruye explícitamente a **preservar los `code` existentes**.
  3. `validate_contract_node`: valida en Python puro todas las reglas de `CurriculumSeedSchema` (`CODE_REGEX`, unicidad de códigos, referencias cruzadas de `paired_unit_code` y `recycles_item_codes`, claves `support/core/plus`, `term` 1–3, `unit_type` y `item_type` válidos).
  4. `pedagogical_audit_node`: verifica inglés británico (`colour`, `maths`, `rubber`, `rubbish` vs americanismos), ausencia de nombres propios de alumnos reales, presencia de al menos 1 ejemplo por ítem y genera `warnings` no bloqueantes (ej. *"Unidad X tiene 12 ítems; considera dividirla"*, *"Páginas 14-15 del booklet parecen escaneadas"*).
- **Endpoint interno:** añadir `POST /internal/homework/curriculum/ingest` en `ai_service/app/api/v1/endpoints/homework.py` protegido con `verify_internal_api_key` y timeout ampliado (hasta 120 s para booklets completos).

---

## 3. Fase 2 (`HW-BE-07`) — Persistencia de Borradores, Tareas Celery y API REST (`backend`)

### 3.1. Dependencia nueva en backend
Añadir a `backend/requirements.txt` (y `backend/pyproject.toml`):
- `python-multipart>=0.0.9` (necesario en FastAPI para recibir `UploadFile` vía `multipart/form-data`).

### 3.2. Migración Alembic `008` y Modelo de Borrador
- Nueva migración: `backend/alembic/versions/008_create_curriculum_ingestion_jobs.py`.
- Nueva tabla `curriculum_ingestion_jobs` en `backend/app/homework/models.py`:
  - `id` (UUID), `created_by` (FK `users.id`), `target_profile_code` (String 50), `mode` (`create` | `update`), `status` (`queued` | `processing` | `ready_for_review` | `published` | `failed`), `source_files_meta` (JSON: nombres, tamaños, roles — **sin almacenar binarios en BD**), `draft_json` (JSON editable), `extraction_summary` (JSON), `warnings_json` (JSON), `validation_errors` (JSON), `load_report_json` (JSON resultante de `SeedLoadReport`), `error_message` (Text), `created_at`, `updated_at`, `published_at`.

### 3.3. Cliente HTTP, Servicio y Tarea Celery
- **Cliente IA (`backend/app/homework/ai_client.py`):** añadir método `ingest_curriculum(request, timeout=120.0)` que invoca `POST /internal/homework/curriculum/ingest` y registra consumo vía `TokenUsageService` (`operation_type="curriculum_ingestion"`).
- **Almacenamiento temporal seguro:** al subir archivos por API, el backend los guarda temporalmente por `job_id` (`/tmp/get_ingest/<job_id>/`) para que el worker de Celery los lea, y los **elimina en un bloque `finally`** en cuanto termina la extracción.
- **Tarea Celery (`backend/app/homework/tasks.py`):**
  - `homework.ingest_curriculum_documents(job_id: str)`: cambia estado a `processing`, lee archivos temporales, carga `existing_curriculum_json` si el perfil ya existe en BD, llama a `ai_service`, valida el `draft_json` con `CurriculumSeedSchema`, persiste el borrador (`ready_for_review`) o marca `failed`, y purga los archivos temporales.
  - Fallback síncrono controlado cuando `CELERY_TASK_ALWAYS_EAGER=true`.
- **Servicio (`backend/app/homework/ingestion_service.py`):**
  - `create_ingestion_job(...)`
  - `update_draft_and_validate(db, job_id, draft_json)` → valida en vivo con `CurriculumSeedSchema` y calcula **diff simulado** contra BD (qué unidades/ítems se crearán, actualizarán o quedarán sin cambios, y alerta si se intentó renombrar/eliminar un `code` existente).
  - `publish_ingestion_job(db, job_id)` → invoca `load_curriculum_seed(db, seed)` (reutilizando `loader.py`), guarda `SeedLoadReport` y marca `published`.
  - `export_profile_as_seed_json(db, profile_id)` → serializa un perfil de BD de vuelta a un `CurriculumSeedSchema` JSON exacto.

### 3.4. Endpoints REST (estrictamente `ADMIN` only)
En `backend/app/homework/routers.py` (con `require_admin = require_role(UserRole.ADMIN)`):

| Método y Ruta | Función |
|---|---|
| `POST /api/v1/homework/curriculum/ingest` | Recibe `multipart/form-data` (archivos + metadatos del perfil + etiquetas por archivo) → devuelve `202 Accepted` con `job_id`. |
| `GET /api/v1/homework/curriculum/ingest` | Lista historial de jobs de ingesta recientes (estado, perfil, fecha, autor). |
| `GET /api/v1/homework/curriculum/ingest/{job_id}` | Devuelve estado actual, progreso, `draft_json`, `warnings`, `validation_errors` y diff previo contra BD. |
| `PATCH /api/v1/homework/curriculum/ingest/{job_id}` | Guarda cambios del borrador editado desde la web y revalida contra `CurriculumSeedSchema`. |
| `POST /api/v1/homework/curriculum/ingest/{job_id}/publish` | Ejecuta `load_curriculum_seed()` en BD y devuelve `SeedLoadReport`. |
| `POST /api/v1/homework/curriculum/import-json` | Permite subir directamente un `.json` (con flag `dry_run=true|false`) para cargas técnicas rápidas desde la web. |
| `GET /api/v1/homework/curriculum/profiles/{profile_id}/export-json` | Descarga el perfil actual en formato `CurriculumSeedSchema` JSON (para sincronizar cambios web hacia Git). |

---

## 4. Fase 3 (`HW-DATA-02`) — Camino 1: Automatización por CLI para Equipo Técnico

### 4.1. Nuevo CLI: `backend/app/homework/seeds/ingest_cli.py`
Comandos soportados:

```bash
# 1. Generar borrador JSON desde una carpeta de PDFs/DOCX + validar con CurriculumSeedSchema
python -m app.homework.seeds.ingest_cli \
  --source-dir ../docs/curriculum-sources/get2 \
  --code GET_2 \
  --name "GET 2 (Team Up Now 2 + Pre-A1 Starters)" \
  --age-min 7 --age-max 8 --cefr Pre-A1 \
  --out app/homework/seeds/get2_curriculum.json

# 2. Igual, cargando directamente a la BD tras pasar validación
python -m app.homework.seeds.ingest_cli \
  --source-dir ../docs/curriculum-sources/get2 \
  --code GET_2 \
  --name "GET 2 (Team Up Now 2 + Pre-A1 Starters)" \
  --age-min 7 --age-max 8 --cefr Pre-A1 \
  --out app/homework/seeds/get2_curriculum.json \
  --load

# 3. Actualizar un nivel ya existente (preservando códigos actuales en BD/JSON)
python -m app.homework.seeds.ingest_cli \
  --source-dir ../docs/curriculum-sources/get3 \
  --merge-existing app/homework/seeds/get3_curriculum.json \
  --out app/homework/seeds/get3_curriculum.json

# 4. Exportar desde BD a JSON (para traer a Git cambios hechos desde la web)
python -m app.homework.seeds.ingest_cli \
  --export-profile GET_3 \
  --out app/homework/seeds/get3_curriculum.json
```

### 4.2. Características del CLI
- **Auto-clasificación de archivos por nombre:** detecta heurísticamente `booklet`, `bridging`, `phonics`, `teacher_guide`, con soporte de mapeo manual `--file path/to.pdf:booklet`.
- **Salida limpia y reproducible:** guarda JSON con `indent=2`, `ensure_ascii=False`, e imprime archivos procesados, páginas leídas, posibles páginas escaneadas, resumen de unidades/ítems, `warnings`, tokens/coste USD y resultado de `parse_seed_file()` (y `load_curriculum_seed()` si se pasó `--load`).
- **Modo `--mock`:** permite probar todo el flujo del CLI sin gastar tokens ni requerir API key en CI.
- **Compatibilidad total con `loader.py`:** el archivo generado puede revisarse en el editor y cargarse después con `python -m app.homework.seeds.loader --file ...`.

---

## 5. Fase 4 (`HW-FE-04`) — Camino 2: Interfaz Web para Dirección (`/curriculum`)

### 5.1. Navegación y rutas (`frontend/src/`)
- Añadir ruta `ADMIN`-only en `frontend/src/routes/AppRoutes.tsx`: `/curriculum` → `CurriculumManagementPage`.
- Añadir ítem en `frontend/src/components/layout/Sidebar.tsx` bajo **Administración**: **`Currículos y Booklets`** (junto a `Cursos` y `Gestión de Usuarios`) y título en `Navbar.tsx`.

### 5.2. Estructura de componentes (`frontend/src/features/curriculum/`)
- `api/curriculumAdminApi.ts`: cliente tipado para los endpoints de `/api/v1/homework/curriculum/*`.
- `types/curriculumIngest.ts`: tipos TypeScript espejados de `CurriculumSeedSchema` y `CurriculumIngestionJob`.
- `pages/CurriculumManagementPage.tsx`:
  - Listado de perfiles cargados en BD con contador de unidades/ítems, CEFR, edad, **`Exportar JSON`** y **`Actualizar con nuevos materiales`**.
  - Botones superiores: **`Importar JSON`** (modal rápido con vista previa `dry_run`) y CTA principal **`Cargar Booklet / Planificación con IA`**.
  - Sección **`Importaciones recientes`** para retomar borradores `ready_for_review` en cualquier momento.
- `components/CurriculumUploadModal.tsx`:
  - Zona *drag & drop* multi-archivo (`.pdf`, `.docx`, `.txt`, `.md`) con validación de tamaño y selector de tipo por archivo (`Booklet`, `Bridging`, `Phonics`, `Guía docente`).
  - Formulario de metadatos del perfil (`Código`, `Nombre`, `Edad mín/máx`, `CEFR`, `Minutos/sesión`, `Ejercicios diarios/viernes`, checkboxes de los 7 arquetipos, instrucciones opcionales). En modo *"Actualizar perfil existente"*, pre-rellena y bloquea `code`.
- `components/IngestionProgressBanner.tsx`:
  - Polling cada 2 s a `GET /curriculum/ingest/{job_id}` mostrando progreso claro (`En cola` → `Extrayendo y generando con IA` → `Listo para revisar` / `Error con botón Reintentar`).
- `components/CurriculumDraftEditor.tsx`:
  - **Banner de advertencias y validación en vivo:** muestra `warnings` (incluidas páginas escaneadas) y errores de esquema.
  - **Editor visual por unidades e ítems:** añadir/editar/eliminar/reordenar unidades e ítems, chips de vocabulario, estructuras, `common_traps`, pestañas de `scaffolding_rules` (`Support` / `Core` / `Plus`), `few_shot_examples` y `recycles_item_codes`.
  - **Protección de códigos existentes:** los `code` ya presentes en BD se muestran bloqueados (`En BD`) para evitar huérfanos.
  - **Pestaña opcional `JSON avanzado`** con validación instantánea.
  - **Barra inferior:** `Guardar borrador`, `Descargar JSON` y **`Publicar currículo en la plataforma`** (modal de confirmación con diff previo `+creados ~actualizados`).

---

## 6. Fase 5 (`HW-QA-02`) — Plan de Pruebas y Verificación

1. **Tests unitarios (`ai_service`):**
   - Extracción de `.pdf`, `.docx` y `.txt` (tablas, archivos corruptos, exceso de tamaño y detección de PDF escaneado `< 30` chars).
   - Verificación de redacción PII en guías docentes con nombres reales de alumnos.
   - Grafo `curriculum_ingestor` en modo `mock` y con reintento automático ante error de contrato.
2. **Tests unitarios e integración (`backend`):**
   - RBAC: `TEACHER` y `STUDENT` reciben `403 Forbidden`; solo `ADMIN` accede.
   - Ciclo completo de `CurriculumIngestionJob`: subida → limpieza garantizada de archivos temporales en `finally` → edición `PATCH` → `publish` → verificación en `GET /curriculum/profiles` + `export-json` round-trip.
   - Protección de códigos existentes en modo actualización (`version += 1`, 0 borrados).
   - Pruebas del CLI `ingest_cli.py` con `--mock`, `--out`, `--load` y `--export-profile`.
3. **Prueba real con materiales de la academia:**
   - Ejecutar `ingest_cli.py` contra `docs/curriculum-sources/get3/` verificando que el JSON generado pasa `loader.py --dry-run` sin errores y sin filtrar nombres de alumnos reales.
4. **Tests y build de Frontend (`frontend`):**
   - `npm run build` (`tsc -b && vite build`) sin errores y verificación E2E en navegador con cuenta `Dirección`.
5. **Calidad estática y documentación:**
   - `ruff check .`, `ruff format --check .`, `mypy --strict app tests` en `backend` y `ai_service`.
   - Actualizar `docs/MANUAL_DE_USUARIO.md` y `docs/guias/GUIA_DIRECCION.md` con el nuevo flujo web `/curriculum`.

---

## 7. Orden de Ejecución

| Fase | Tarea | Entregable | Depende de |
|---|---|---|---|
| **Fase 1** | `HW-AI-04` | Extractor PDF (`pypdf`)/DOCX + Grafo LangGraph `curriculum_ingestor` (`INGEST_LLM_MODEL_NAME`) en `ai_service` | — |
| **Fase 2** | `HW-BE-07` | Migración `008`, `CurriculumIngestionJob`, Celery task (borrado temporal en `finally`) y endpoints `ADMIN` en `backend` | Fase 1 |
| **Fase 3** | `HW-DATA-02` | Camino 1: `ingest_cli.py` (`--source-dir`, `--load`, `--merge-existing`, `--export-profile`) | Fases 1–2 |
| **Fase 4** | `HW-FE-04` | Camino 2: Pantalla `/curriculum`, wizard de subida y editor visual de borrador en `frontend` | Fase 2 |
| **Fase 5** | `HW-QA-02` | Suite de pruebas, prueba real con `GET 3` y actualización de manuales | Fases 3–4 |
