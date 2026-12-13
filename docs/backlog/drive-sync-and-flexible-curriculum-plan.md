# Plan de Implementación — Currículo Flexible (Sin Booklets) y Sincronización Automática con Google Drive

**Versión:** 1.0  
**Estado:** Planificado (Listo para implementación)  
**Relación:** Extensión del [Plan de Carga Curricular](curriculum-ingestion-plan.md) y [Backlog de Deberes Inteligentes](homework-backlog.md)  
**Identificadores propuestos:** `HW-AI-05`, `HW-BE-08`, `HW-BE-09`, `HW-FE-05`, `HW-QA-03`

---

## 1. Objetivo y Principio Arquitectónico

Resolver dos fricciones operativas clave de la academia sobre una arquitectura en **dos capas diferenciadas**:

1. **Asimetría de materiales entre cursos:** soportar tanto cursos con documentación completa (*Booklet + Bridging + Guía*, ej. *GET 3*) como cursos **sin booklets** o con planificaciones anuales/semanales poco detalladas, mediante extracción tabular (`.xlsx`/`.csv`/Google Sheets), entrada rápida de texto y un modo controlado de **enriquecimiento pedagógico asistido (`syllabus_expand`)**.
2. **Eliminación de subidas manuales recurrentes:** vincular documentos institucionales de **Google Drive (`@getidiomas.es`)** usando una **Google Service Account de solo lectura (`drive.readonly`)** para que:
   - **Capa 1 (Anual — por `CurriculumProfile`):** el *Google Sheet* de planificación anual (y opcionalmente carpeta de booklets) alimente y actualice el currículo del nivel en borrador con *diff* seguro.
   - **Capa 2 (Semanal / Día a día — por `Course`):** el *Google Doc* de planificación viva de cada grupo se sincronice automáticamente con `WeeklyClassLog` (ítems vistos + `teacher_notes`), permitiendo al **Admin** elegir por curso entre **Modo Copiloto (borrador para revisión docente)** y **Modo Piloto Automático (publicación automática con red de seguridad por confianza)**.

```mermaid
flowchart LR
    subgraph Drive["Google Drive (@getidiomas.es · Service Account drive.readonly)"]
        SHEET["Google Sheet Anual<br/>(Capa 1: por Nivel)"]
        BKL["Booklets / Bridging<br/>(Opcional)"]
        DOC["Google Doc de Clases<br/>(Capa 2: por Grupo/Curso)"]
    end

    subgraph Backend["Backend (FastAPI + Celery Beat)"]
        DCLIENT["Async GoogleDriveClient<br/>(metadata check + export)"]
        SYNC1["DriveSyncService — Capa 1<br/>(skip si no cambió -> Job UPDATE)"]
        SYNC2["DriveSyncService — Capa 2<br/>(skip si no cambió -> WeeklyClassLog)"]
        DB[("PostgreSQL / SQLite<br/>drive_sync_sources / runs<br/>curriculum_* / weekly_class_logs")]
    end

    subgraph AI["AI Service (FastAPI + LangGraph)"]
        EXT["DocumentExtractor<br/>(PDF, DOCX, XLSX, CSV, TXT + PII)"]
        ING["curriculum_ingestor<br/>(strict_extract | syllabus_expand)"]
        MATCH["weekly_plan_matcher<br/>(Doc reciente + catálogo + historial)"]
    end

    SHEET --> DCLIENT
    BKL -.-> DCLIENT
    DOC --> DCLIENT

    DCLIENT -->|"modifiedTime/hash cambió"| SYNC1
    DCLIENT -->|"modifiedTime/hash cambió"| SYNC2

    SYNC1 --> EXT --> ING -->|"Borrador + diff (READY_FOR_REVIEW)"| DB
    SYNC2 --> EXT --> MATCH -->|"matched_items + teacher_notes + confidence"| SYNC2
    SYNC2 -->|"Copiloto: DRAFT<br/>Piloto auto (alta conf.): PUBLISHED"| DB
```

### Invariantes que se preservan
- **Contrato curricular único:** Capa 1 sigue produciendo exclusivamente `CurriculumSeedSchema v1.0` ([schema.py](file:///home/nahuel/projects/get/project-root/backend/app/homework/seeds/schema.py)) y persistiendo únicamente vía `load_curriculum_seed()` ([loader.py](file:///home/nahuel/projects/get/project-root/backend/app/homework/seeds/loader.py)), sin borrar unidades/ítems ni romper UUIDs.
- **Mínimo privilegio en Google Drive:** solo scope `https://www.googleapis.com/auth/drive.readonly` mediante Service Account compartida como **Lector** en la carpeta de planificaciones. La app nunca modifica ni elimina archivos en Drive.
- **Privacidad ZDR y RGPD de menores:** ningún binario de Drive se persiste en BD ni en almacenamiento permanente; el contenido exportado se procesa en memoria y pasa obligatoriamente por `PIISanitizer` + redacción de nombres de alumnos/docentes antes de salir hacia el LLM.
- **Coste $0 sin cambios:** antes de descargar o invocar IA, Celery verifica `modifiedTime` / `version` / `content_hash`. Si no hubo edición en Drive, la ejecución se marca `skipped_unchanged` sin consumir tokens.
- **Protección de trabajo docente en Piloto Automático:**
  - Nunca sobrescribe un `WeeklyClassLog` que ya esté en estado `PUBLISHED` para esa semana.
  - Si el matcher devuelve `confidence = "low"` o `0` ítems emparejados, **cae automáticamente a `DRAFT` (Copiloto)** y registra el motivo para revisión humana.
- **Observabilidad de costes (`TokenUsageLog`):** Capa 1 registra bajo `operation_type = "curriculum_ingestion"` y Capa 2 bajo `operation_type = "weekly_plan_matching"`.

---

## 2. Fase 1 (`HW-AI-05`) — Extracción Tabular, Modo `syllabus_expand` y Grafo `weekly_plan_matcher` (`ai_service`)

### 2.1. Dependencias nuevas
Añadir a `ai_service/requirements.txt` y `ai_service/pyproject.toml`:
- `openpyxl>=3.1.2` (lectura de `.xlsx` y exportaciones de Google Sheets preservando pestañas y celdas combinadas).

### 2.2. Ampliación de `DocumentExtractor` (`ai_service/app/core/document_extractor.py`)
- Ampliar `ALLOWED_EXTENSIONS` a `{".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx"}`.
- Ampliar `CurriculumDocumentRole` en `ai_service/app/schemas/curriculum_ingest.py` añadiendo `"annual_plan"` y `"lesson_plan"` (manteniendo retrocompatibilidad con `"booklet"`, `"bridging"`, `"phonics"`, `"teacher_guide"`, `"syllabus"`, `"other"`).
- **Extractor `.xlsx` / `.csv`:**
  - Lee cada hoja no vacía propagando valores de celdas combinadas (crucial para columnas como `TERM 1`, `TERM 2`, `TERM 3` en los *Year Long Plans* de la academia).
  - Serializa cada hoja como tabla Markdown limpia (`## Sheet: <nombre>`) eliminando filas/columnas completamente vacías.
  - Aplica `PIISanitizer.sanitize(..., force=True)` y detección de columnas de listados de alumnos (mismo resguardo que en `.docx`).

### 2.3. Mejoras al grafo `curriculum_ingestor` (`ai_service/app/graphs/curriculum_ingestor/`)
1. **Modo de enriquecimiento (`enrichment_mode`):**
   - Añadir a `CurriculumIngestRequest`: `enrichment_mode: Literal["strict_extract", "syllabus_expand"] = "strict_extract"`.
   - **`strict_extract` (por defecto):** comportamiento actual para cursos con Booklet + Bridging.
   - **`syllabus_expand` (cursos sin booklet o planificación breve):**
     - Instruye al LLM a tomar la estructura del Sheet anual / índice breve (unidades, trimestres, libro editorial, gramática, vocabulario, pronunciación, exam skills y nivel CEFR) y **generar el contenido pedagógico operativo completo** que requiere el generador de deberes:
       - Listas concretas de vocabulario y estructuras en inglés británico acordes al nivel CEFR y edad.
       - `common_traps` específicos de hispanohablantes.
       - `scaffolding_rules` diferenciadas (`support` / `core` / `plus`).
       - Al menos 1 `few_shot_example` por ítem usando `allowed_archetypes`.
     - Marca cada ítem expandido sin fuente detallada incluyendo `"ai_enriched": true` dentro de `target_content` (compatible 100% con `CurriculumSeedSchema v1.0` sin cambios de esquema) y agrega un aviso resumen en `warnings` indicando cuántos ítems fueron enriquecidos por IA para revisión rápida de Dirección.
2. **Merge seguro en modo `UPDATE` (corrección de preservación):**
   - Actualizar `build_curriculum_user_prompt()` en [prompts.py](file:///home/nahuel/projects/get/project-root/ai_service/app/graphs/curriculum_ingestor/prompts.py) para pasar un resumen del `target_content` existente (no solo los códigos) cuando `existing_curriculum_json` está presente.
   - Añadir un paso determinista de respaldo en `validate_contract_node` ([guardrails.py](file:///home/nahuel/projects/get/project-root/ai_service/app/graphs/curriculum_ingestor/guardrails.py)): si un ítem existente perdió vocabulario/ejemplos ricos provenientes de un booklet al actualizar únicamente la planificación anual, fusionar preservando los datos previos en lugar de vaciarlos.

### 2.4. Nuevo grafo `weekly_plan_matcher` (`ai_service/app/graphs/weekly_plan_matcher/`)
Archivos a crear:
- `ai_service/app/schemas/weekly_plan_match.py`:
  - `WeeklyPlanMatchRequest`:
    - `course_name: str`, `profile: CurriculumProfileMetadata`
    - `target_week_start: date`, `target_week_end: date`
    - `document: CurriculumDocumentInput` (Google Doc exportado a `.docx`/`.txt`)
    - `curriculum_items: list[CatalogItemSummary]` (`code`, `unit_code`, `unit_title`, `term`, `title`, `item_type`, `vocabulary_preview`, `structures_preview`)
    - `recent_weekly_logs: list[RecentWeeklyLogContext]` (últimas 3–4 semanas del curso con `week_start_date` e `item_codes` ya impartidos)
    - `use_mock: bool = False`
  - `WeeklyPlanMatchResponse`:
    - `matched_item_codes: list[str]` (códigos válidos del catálogo, 0..6)
    - `teacher_notes_summary: str` (resumen pedagógico limpio y anónimo para `WeeklyClassLog.teacher_notes`, máx. 1.000 chars)
    - `detected_date_label: str | None`
    - `confidence: Literal["high", "medium", "low"]`
    - `confidence_reason: str`
    - `unmatched_topics: list[str]` (contenidos del Doc que no encajan con ningún ítem actual del currículo)
    - `warnings: list[str]`
    - `prompt_version: str`, `model_used: str`, `token_usage: TokenUsageSummary`
- `ai_service/app/graphs/weekly_plan_matcher/`:
  - `state.py`, `prompts.py`, `guardrails.py`, `mock_generator.py`, `nodes.py`, `pipeline.py`.
- **Topología de 3 nodos (tolerante a formatos heterogéneos de Docs):**
  1. `extract_and_window_node`: ejecuta `DocumentExtractor` + `PIISanitizer` (obligatorio). Si el Doc es extenso (ej. planificaciones acumuladas de todo el trimestre), aplica heurística flexible de ventana temporal (busca fechas/semanas cercanas a `target_week_start..target_week_end` en inglés o español, o en su defecto conserva las últimas secciones no vacías del documento — sin depender de un formato único como `DATE:`).
  2. `match_curriculum_node`: llama al LLM (`settings.INGEST_LLM_MODEL_NAME` vía `ZDRClientManager`, salida JSON estricta) cruzando el fragmento reciente del Doc contra `curriculum_items` y `recent_weekly_logs` (para progresión natural dentro de una unidad si el Doc es muy breve).
  3. `validate_match_node`: valida en Python puro que todos los `matched_item_codes` pertenezcan al catálogo enviado, re-sanitiza `teacher_notes_summary` (0 PII), degrada `confidence` a `"low"` si `matched_item_codes` queda vacío o hay ambigüedad crítica, y consolida `token_usage`.
- **Endpoint interno:** `POST /internal/homework/weekly-plan/match` en `ai_service/app/api/v1/endpoints/homework.py` protegido con `verify_internal_api_key`.

---

## 3. Fase 2 (`HW-BE-08`) — Migración `014`, Modelos y Conector Async de Google Drive (`backend`)

### 3.1. Dependencias y configuración
- Añadir a `backend/requirements.txt` y `backend/pyproject.toml`:
  - `google-auth>=2.35.0` (firma JWT de Service Account; las llamadas HTTP a Drive API v3 se ejecutan de forma 100% asíncrona con `httpx` ya presente, cumpliendo `ADR-001`).
- Añadir a `backend/app/core/config.py` y `.env.example`:
  - `GOOGLE_DRIVE_ENABLED: bool = False`
  - `GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON: str | None = None` *(JSON crudo o base64)*
  - `GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE: str | None = None` *(ruta a archivo secreto montado en contenedor)*
  - `GOOGLE_DRIVE_ROOT_FOLDER_ID: str | None = None` *(opcional: carpeta raíz para selector en UI)*
  - `GOOGLE_DRIVE_TIMEOUT_SECONDS: float = 30.0`

### 3.2. Migración Alembic `014` (`backend/alembic/versions/014_create_drive_sync_tables.py`)
Nuevos enums y tablas en `backend/app/homework/models.py`:

1. **`drive_sync_sources`** (`DriveSyncSource`):
   - `id` (UUID PK)
   - `scope_type`: `curriculum_profile` | `course`
   - `curriculum_profile_id` (FK `curriculum_profiles.id`, `ON DELETE CASCADE`, nullable, index)
   - `course_id` (FK `courses.id`, `ON DELETE CASCADE`, nullable, index)
   - `CheckConstraint`: exactamente uno de `curriculum_profile_id` o `course_id` no nulo, coherente con `scope_type`; índice único parcial por `(curriculum_profile_id, source_role)` y `(course_id, source_role)`.
   - `source_role`: `annual_plan` | `lesson_plan` | `booklet_folder`
   - `drive_file_id` (String 128, not null)
   - `drive_url` (String 500, not null)
   - `drive_file_name` (String 255, nullable)
   - `drive_mime_type` (String 120, nullable)
   - `enrichment_mode`: `strict_extract` | `syllabus_expand` (default `syllabus_expand` para `annual_plan`, `strict_extract` para carpetas de booklets)
   - `sync_enabled` (Boolean, default `True`, not null)
   - `publish_mode`: `copilot_draft` | `auto_publish` (default `copilot_draft`, not null) — **configurable por Admin**
   - `auto_publish_min_confidence`: `high` | `medium` (default `high`, not null)
   - `last_drive_modified_at` (DateTime TZ, nullable)
   - `last_content_hash` (String 64, nullable)
   - `last_synced_at` (DateTime TZ, nullable)
   - `last_sync_status`: `never` | `ok` | `no_changes` | `needs_review` | `error` (default `never`)
   - `last_error` (Text, nullable)
   - `created_by` (FK `users.id`, `ON DELETE SET NULL`, nullable)
   - `created_at`, `updated_at`

2. **`drive_sync_runs`** (`DriveSyncRun`):
   - `id` (UUID PK)
   - `source_id` (FK `drive_sync_sources.id`, `ON DELETE CASCADE`, index)
   - `trigger_type`: `scheduled` | `manual`
   - `triggered_by` (FK `users.id`, `ON DELETE SET NULL`, nullable)
   - `status`: `running` | `skipped_unchanged` | `draft_created` | `published` | `skipped_already_published` | `error`
   - `confidence`: `high` | `medium` | `low` (nullable)
   - `target_week_start` (Date, nullable)
   - `ingestion_job_id` (FK `curriculum_ingestion_jobs.id`, `ON DELETE SET NULL`, nullable)
   - `weekly_log_id` (FK `weekly_class_logs.id`, `ON DELETE SET NULL`, nullable)
   - `summary_json` (JSON/JSONB: ítems emparejados, `detected_date_label`, `unmatched_topics`, `confidence_reason`, o diff de Capa 1)
   - `error_message` (Text, nullable)
   - `started_at`, `finished_at`

### 3.3. Cliente Async de Google Drive (`backend/app/homework/drive_client.py`)
- Protocolo `GoogleDriveClientProtocol` + implementación real `GoogleDriveClient` + `MockGoogleDriveClient` (para CI y tests sin credenciales).
- Autenticación con `google.oauth2.service_account.Credentials` y scope `["https://www.googleapis.com/auth/drive.readonly"]`, renovando el Bearer token en memoria cuando expire.
- Métodos:
  - `parse_drive_file_id(url_or_id: str) -> str`: extrae IDs de URLs de Docs (`/document/d/<id>`), Sheets (`/spreadsheets/d/<id>`), Drive files (`/file/d/<id>`), folders (`/folders/<id>`) o ID directo.
  - `get_service_account_email() -> str | None`: lee `client_email` de la credencial (para mostrarlo en UI).
  - `get_file_metadata(file_id: str) -> DriveFileMetadata`: `GET /drive/v3/files/{id}?fields=id,name,mimeType,modifiedTime,md5Checksum,version,webViewLink&supportsAllDrives=true`.
  - `list_folder_files(folder_id: str) -> list[DriveFileMetadata]`: `GET /drive/v3/files` con `includeItemsFromAllDrives=true&supportsAllDrives=true` (compatible con Unidades Compartidas de `@getidiomas.es`).
  - `download_file_content(meta: DriveFileMetadata) -> tuple[str, bytes]`:
    - Google Docs → export a `.docx` (`files/{id}/export?mimeType=application/vnd.openxmlformats-officedocument.wordprocessingml.document`).
    - Google Sheets → export a `.xlsx` (`files/{id}/export?mimeType=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`), con fallback a `.csv`.
    - PDF / DOCX / XLSX / CSV / TXT nativos → descarga directa (`alt=media`), respetando el límite de 15 MB por archivo.
- Manejo claro de errores HTTP: `403`/`404` devuelven un error accionable indicando exactamente con qué `service_account_email` compartir el archivo o carpeta en Drive.

---

## 4. Fase 3 (`HW-BE-09`) — Servicios de Sincronización, API REST y Celery Beat (`backend`)

### 4.1. Ampliación de `HomeworkAIServiceClient` (`backend/app/homework/ai_client.py`)
- Añadir soporte de `enrichment_mode` en `CurriculumIngestAIRequest` y `ingest_curriculum()`.
- Añadir método `match_weekly_plan(request: WeeklyPlanMatchAIRequest, timeout_seconds: float = 60.0) -> WeeklyPlanMatchAIResponse` llamando a `POST /internal/homework/weekly-plan/match`.

### 4.2. Ampliación de ingesta manual (`backend/app/homework/ingestion_service.py`)
- Ampliar `ALLOWED_EXTENSIONS` a `{".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx"}`.
- Aceptar `enrichment_mode` (`strict_extract` | `syllabus_expand`) y `pasted_text: str | None` (convertido a archivo virtual `pasted_plan.txt`) en `create_ingestion_job()` y en `POST /api/v1/homework/curriculum/ingest`.

### 4.3. Servicio `DriveSyncService` (`backend/app/homework/drive_sync_service.py`)
1. **`validate_link(url_or_id)`:** verifica conectividad y permisos con Drive API y devuelve metadatos del archivo/carpeta.
2. **`sync_profile_source(db, source_id, trigger_type, triggered_by, force=False)` (Capa 1):**
   - Si el archivo/carpeta no cambió (`modifiedTime` / hash compuesto de hijos igual al guardado) y `not force` → crea `DriveSyncRun(status="skipped_unchanged")` y termina con coste $0.
   - Si cambió → descarga en memoria, invoca `CurriculumIngestionService.create_ingestion_job(...)` con `enrichment_mode=source.enrichment_mode`, enlaza `run.ingestion_job_id`, actualiza `last_drive_modified_at`/`last_content_hash` y marca `source.last_sync_status = "needs_review"` (Capa 1 siempre pasa por revisión en `/curriculum` antes de publicar en BD).
3. **`sync_course_weekly_source(db, source_id, target_week_start=None, trigger_type="scheduled", triggered_by=None, force=False)` (Capa 2):**
   - Calcula `target_week_start` (lunes de la semana actual en `Europe/Madrid` si no se indica).
   - Comprueba si ya existe un `WeeklyClassLog` para `(course_id, target_week_start)`:
     - Si ya está en `PUBLISHED` → registra `DriveSyncRun(status="skipped_already_published")` sin tocar nada.
   - Verifica `modifiedTime` en Drive; si no cambió y ya hay sync previo para esa misma semana y `not force` → `skipped_unchanged` ($0).
   - Descarga el Google Doc en memoria, calcula SHA-256 (`content_hash`); si coincide con `last_content_hash` en la misma semana y `not force` → `skipped_unchanged`.
   - Carga el catálogo de `CurriculumItem` del `CurriculumProfile` del curso y las últimas 4 semanas de `WeeklyClassLog`.
   - Invoca `ai_client.match_weekly_plan(...)` y registra consumo en `TokenUsageLog` (`operation_type="weekly_plan_matching"`).
   - Crea o actualiza el `WeeklyClassLog` de `target_week_start` en estado `DRAFT` con `matched_item_codes` y `teacher_notes_summary` (respetando la integridad de `WeeklyLogItem`).
   - **Regla Copiloto vs Piloto Automático:**
     - Evalúa `should_auto_publish`:
       - `source.publish_mode == "auto_publish"`
       - `len(matched_item_codes) >= 1`
       - `confidence == "high"` (o `confidence in {"high", "medium"}` si `auto_publish_min_confidence == "medium"`)
     - Si `should_auto_publish` es verdadero → invoca el servicio existente de publicación de `WeeklyClassLog` (disparando generación de packs y tokens) y marca `DriveSyncRun(status="published")`, `source.last_sync_status = "ok"`.
     - Si es falso → conserva el `WeeklyClassLog` en `DRAFT`, marca `DriveSyncRun(status="draft_created")` y `source.last_sync_status = "needs_review"`.

### 4.4. Endpoints REST (`backend/app/homework/routers.py`)

| Método y Ruta | Rol | Función |
|---|---|---|
| `GET /api/v1/homework/drive/status` | `ADMIN` | Indica si Drive está configurado, devuelve `service_account_email` (para compartir) y `root_folder_id` si existe. |
| `POST /api/v1/homework/drive/validate-link` | `ADMIN` | Valida una URL de Google Drive y devuelve nombre, tipo (`sheet`/`doc`/`folder`), última edición o error de permisos. |
| `GET /api/v1/homework/drive/folder-files` | `ADMIN` | Lista archivos dentro de una carpeta de Drive (opcional para selector visual). |
| `GET/PUT/DELETE /api/v1/homework/curriculum/profiles/{profile_id}/drive-source` | `ADMIN` | Consulta, vincula/actualiza o desvincula el Sheet anual o carpeta de booklets del perfil. |
| `POST /api/v1/homework/curriculum/profiles/{profile_id}/drive-sync` | `ADMIN` | Ejecuta sincronización manual de Capa 1 (`force=true|false`). |
| `GET/PUT/DELETE /api/v1/homework/courses/{course_id}/drive-source` | `ADMIN` | Consulta, vincula/actualiza o desvincula el Google Doc semanal del curso + toggles `sync_enabled`, `publish_mode` (`copilot_draft` \| `auto_publish`) y `auto_publish_min_confidence`. |
| `POST /api/v1/homework/courses/{course_id}/drive-sync` | `ADMIN`, `TEACHER` *(asignado)* | Ejecuta sincronización manual de Capa 2 para la semana actual (o `week_start_date` indicada). |
| `GET /api/v1/homework/courses/{course_id}/drive-sync/runs` | `ADMIN`, `TEACHER` *(asignado)* | Historial reciente de sincronizaciones del curso (estado, confianza, fecha detectada, temas sin match). |

### 4.5. Tareas Celery y Celery Beat (`backend/app/homework/tasks.py`, `backend/app/core/celery_app.py`)
- `homework.sync_course_weekly_drive_plans`: programada **Lunes a Viernes a las 21:00 (`Europe/Madrid`)** → recorre cursos activos con `drive_sync_sources.sync_enabled = true` (`scope_type='course'`) y ejecuta `sync_course_weekly_source` por cada uno (errores aislados por curso para que un permiso faltante no detenga a los demás).
- `homework.sync_curriculum_annual_drive_plans`: programada **Domingos a las 04:00 (`Europe/Madrid`)** → recorre perfiles con `sync_enabled = true` (`scope_type='curriculum_profile'`) y genera borrador `ready_for_review` solo si el Sheet/carpeta cambió.

---

## 5. Fase 4 (`HW-FE-05`) — Interfaz Web (`frontend`)

### 5.1. Panel de Currículos (`/curriculum` — `ADMIN`)
- **`CurriculumUploadModal.tsx`:**
  - Aceptar `.csv` y `.xlsx` además de `.pdf`, `.docx`, `.txt`, `.md`.
  - Añadir selector claro de **Modo de carga**:
    - *Extracción fiel (tengo Booklets / Bridging detallados)* → `strict_extract`.
    - *Asistido por IA (solo planificación anual / índice breve, sin booklets)* → `syllabus_expand`.
  - Añadir pestaña **"Pegar índice o texto"** para cursos donde se copia directamente el temario sin subir archivo.
- **`CurriculumDraftEditor.tsx`:**
  - Mostrar badge **"Sugerido por IA"** en ítems donde `target_content.ai_enriched === true` y filtro rápido *"Solo sugeridos por IA"* para acelerar la revisión de Dirección.
- **Nuevo modal/panel `DriveProfileSourceModal.tsx` (desde `CurriculumManagementPage.tsx`):**
  - Muestra el email de la Service Account con botón **Copiar email** e instrucciones breves (*"Compartí la carpeta o Sheet como Lector"*).
  - Campo para pegar URL del Google Sheet anual + botón **"Probar conexión"**.
  - Toggle de sincronización automática semanal + botón **"Sincronizar ahora"** + indicador del último estado.

### 5.2. Gestión de Cursos (`CourseModal.tsx` / `CourseDetailPage.tsx` — `ADMIN`)
- Nueva sección **"Planificación Semanal en Google Drive"**:
  - Campo URL del Google Doc del grupo + botón **"Probar conexión"** (valida nombre y permiso al instante).
  - Toggle **Sincronización automática activa** (`sync_enabled`).
  - Selector de **Modo de publicación** (`publish_mode`):
    - **Copiloto (Borrador):** pre-marca el checklist semanal y espera confirmación del docente.
    - **Piloto automático:** publica automáticamente los deberes si la confianza de la IA es alta (si hay ambigüedad, cae a borrador y avisa).
  - Selector opcional de umbral de confianza (`Solo confianza alta` / `Alta o media`) cuando Piloto automático está activo.
  - Tabla compacta con las últimas 5 sincronizaciones (`Fecha`, `Estado`, `Confianza`, `Temas detectados`).

### 5.3. Checklist Semanal Docente (`WeeklyLogChecklistPage.tsx` — `TEACHER` / `ADMIN`)
- Si el curso tiene Google Doc vinculado:
  - Mostrar botón **"Sincronizar desde Drive"** en la cabecera del checklist semanal.
  - Cuando el borrador (o publicación) proviene de Drive, mostrar un **banner resumen**:
    - Enlace para abrir el Google Doc original.
    - Badge de confianza (`Alta` / `Media` / `Revisar`) y fecha detectada en el Doc.
    - Aviso si hubo `unmatched_topics` (ej. *"En tu planificación aparece 'Halloween craft' que no figura en el currículo anual; revisá si querés añadirlo en notas"*).
  - El docente conserva control total para ajustar tildes o `teacher_notes` antes de publicar (en modo Copiloto).

---

## 6. Fase 5 (`HW-QA-03`) — Plan de Pruebas, Verificación y Documentación

1. **Tests unitarios (`ai_service`):**
   - Extracción de `.csv` y `.xlsx` (incluyendo celdas combinadas de `TERM 1/2/3` modeladas sobre el formato real de `GET 3 Year Long Plan`) y redacción PII.
   - Modo `syllabus_expand` en `curriculum_ingestor`: verifica generación completa de `vocabulary`, `common_traps`, `scaffolding_rules`, `few_shot_examples`, marca `ai_enriched: true` y validación estricta de `CurriculumSeedSchema`.
   - Preservación en modo `UPDATE`: verifica que actualizar un perfil con solo una planificación anual no vacía contenido previo de un booklet.
   - Grafo `weekly_plan_matcher`: pruebas con 3 formatos distintos de Google Doc (tabla `DATE:` tipo *GET 3 Monday*, encabezados `Week N`, y texto libre breve), sanitización PII de nombres de alumnos, filtrado de códigos inválidos y degradación a `confidence = "low"` cuando es ambiguo.
2. **Tests unitarios e integración (`backend`):**
   - `parse_drive_file_id` con todos los formatos de URL de Google Drive/Docs/Sheets/Folders.
   - `DriveSyncService` con `MockGoogleDriveClient`:
     - Skip con coste $0 cuando `modifiedTime` / `content_hash` no cambia.
     - Capa 1: cambio en Sheet → crea `CurriculumIngestionJob` en `READY_FOR_REVIEW`.
     - Capa 2 en `copilot_draft` → crea/actualiza `WeeklyClassLog` en `DRAFT` sin publicar.
     - Capa 2 en `auto_publish` con `confidence="high"` → publica `WeeklyClassLog` y dispara generación de packs.
     - Capa 2 en `auto_publish` con `confidence="low"` → cae de forma segura a `DRAFT`.
     - Capa 2 sobre semana ya `PUBLISHED` → no sobrescribe (`skipped_already_published`).
   - RBAC: solo `ADMIN` configura vínculos/modos Drive; `TEACHER` asignado puede ver historial y disparar sync manual de su curso; `TEACHER` no asignado, `STUDENT` y `PARENT` reciben `403`.
3. **Verificación real con fixture de la academia:**
   - Probar ingesta `syllabus_expand` con el CSV real de `GET 3 Year Long Plan` (sin booklets) y matching semanal con [GET 3 (low) Monday 17_40pm (SOPHIE).docx](file:///home/nahuel/projects/get/project-root/docs/curriculum-sources/get3/GET%203%20(low)%20Monday%2017_40pm%20(SOPHIE).docx) verificando 0 fuga de nombres propios.
4. **Frontend y calidad estática:**
   - `npm run build` (`tsc -b && vite build`) y tests unitarios de los nuevos componentes.
   - `ruff check .`, `ruff format --check .`, `mypy --strict app tests` en `backend` y `ai_service`.
5. **Documentación operativa:**
   - Crear `docs/guias/GUIA_CONFIGURACION_GOOGLE_DRIVE.md` con el paso a paso ilustrado para configurar Google Cloud Console + Service Account dentro de Google Workspace (`@getidiomas.es`) y compartir carpetas como Lector.
   - Actualizar `docs/guias/GUIA_DIRECCION.md`, `docs/guias/GUIA_DOCENTES.md` y `docs/MANUAL_DE_USUARIO.md`.

---

## 7. Orden de Ejecución

| Fase | Tarea | Entregable | Depende de |
|---|---|---|---|
| **Fase 1** | `HW-AI-05` | Soporte `.xlsx`/`.csv`, modo `syllabus_expand`, fix merge `UPDATE` y grafo `weekly_plan_matcher` en `ai_service` | — |
| **Fase 2** | `HW-BE-08` | Migración `014` (`drive_sync_sources`, `drive_sync_runs`), configuración y cliente async `GoogleDriveClient` (`drive.readonly`) | — |
| **Fase 3** | `HW-BE-09` | `DriveSyncService` (Capa 1 + Capa 2 Copiloto/Piloto Automático), endpoints REST y tareas Celery Beat | Fases 1–2 |
| **Fase 4** | `HW-FE-05` | UI en `/curriculum`, gestión de cursos (vínculo Drive + toggles Admin) y `WeeklyLogChecklistPage` | Fase 3 |
| **Fase 5** | `HW-QA-03` | Suite de pruebas, prueba con formatos reales de la academia y guía de configuración de Google Workspace | Fases 3–4 |
