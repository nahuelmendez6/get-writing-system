# Task Specification — `HW-AI-04` (Automatización Dual de Carga Curricular CLI + Web)

**ID**: `HW-AI-04` *(sub-tareas integradas: `HW-AI-04`, `HW-BE-07`, `HW-DATA-02`, `HW-FE-04`, `HW-QA-02`)*  
**Phase**: `HW FASE 6 — Escalado Multi-Nivel: Ingesta Curricular Asistida por IA (CLI + Web)`  
**Title**: Ingesta Curricular Asistida por IA (`curriculum_ingestor_graph`), CLI Técnico y Panel Web de Dirección (`/curriculum`)  
**Target Modules**: `ai_service`, `backend`, `frontend`, `docs`  
**Status**: `COMPLETED`  
**Dependencies**: `HW-DATA-01`, `HW-BE-01`, `HW-BE-02`, `HW-DEMO-01`  
**Date**: 2026-12-10  
**Related Plan**: [docs/backlog/curriculum-ingestion-plan.md](../../docs/backlog/curriculum-ingestion-plan.md)

---

## 1. Contexto y Objetivo

Para escalar **Deberes Inteligentes** desde el piloto `GET 3` hacia el resto de niveles de la academia (`GET 1`, `GET 2`, `GET 4–6` y adolescentes) sin transcripción manual de JSON, esta fase automatiza la conversión de materiales reales de la academia (`.pdf` de *booklets* y módulos *bridging*, `.docx` de guías/planificaciones docentes, `.txt` y `.md`) en currículos validados y persistidos en base de datos mediante **dos caminos complementarios sobre un único motor**:

1. **Camino 1 — CLI para Equipo Técnico (`backend/app/homework/seeds/ingest_cli.py`)**: procesa una carpeta de materiales locales y genera un seed versionable en Git (`CurriculumSeedSchema v1.0`), con soporte `--dry-run`, `--load`, `--merge-existing`, `--export-profile` y `--mock`.
2. **Camino 2 — Panel Web para Dirección (`/curriculum`)**: permite a `ADMIN` subir hasta 10 archivos desde el navegador, ejecutar la extracción e ingesta asíncrona en Celery, revisar/editar visualmente el árbol de unidades e ítems con diff previo contra BD y publicar de forma idempotente (más importación/exportación JSON directa).

### Decisiones Arquitectónicas e Invariantes
- **Contrato único (`schema_version = "1.0"`)**: ambos caminos producen exactamente `CurriculumSeedSchema` (`backend/app/homework/seeds/schema.py`, espejado sin acoplamiento en `ai_service/app/schemas/curriculum_ingest.py`).
- **Carga segura e idempotente**: toda escritura en BD pasa exclusivamente por `load_curriculum_seed()` (`backend/app/homework/seeds/loader.py`), que nunca borra unidades/ítems existentes, preserva UUIDs y sube `version` solo ante cambios reales.
- **PDFs ligeros sin OCR costoso**: extracción con `pypdf` y `python-docx` (sin `pymupdf` ni Vision OCR); páginas PDF con `< 30` caracteres se reportan explícitamente en `extraction_summary.suspected_scanned_pages` y `warnings`.
- **Modelo dedicado de ingesta**: variable `INGEST_LLM_MODEL_NAME` (por defecto `gemini-3-flash-preview`) en `ai_service`, desacoplada de `LLM_MODEL_NAME`.
- **Privacidad ZDR y retención cero de archivos**: todo texto extraído pasa por `PIISanitizer` (redactando nombres de alumnos/docentes, emails y teléfonos) antes de enviarse al LLM bajo política ZDR; los archivos temporales subidos vía web se eliminan siempre en un bloque `finally` al concluir el worker Celery.
- **Control presupuestario `BE-14`**: cada ejecución registra tokens y coste estimado en `TokenUsageRecord` bajo `operation_type = "curriculum_ingestion"`.

---

## 2. Alcance Técnico Detallado

### 2.1. Microservicio IA (`ai_service/`) — `HW-AI-04`
1. **Dependencias y configuración** (`requirements.txt`, `pyproject.toml`, `app/core/config.py`, `app/core/token_counter.py`, `.env.example`):
   - Añadidas `pypdf>=5.0.0` y `python-docx>=1.1.2`.
   - Añadido `INGEST_LLM_MODEL_NAME: str = "gemini-3-flash-preview"` y rate cards actualizadas en `token_counter.py`.
   - Añadidas excepciones de dominio en `app/core/exceptions.py`.
2. **Extractor de documentos (`ai_service/app/core/document_extractor.py`)**:
   - Valida extensiones (`.pdf`, `.docx`, `.txt`, `.md`) y límites (máx. 15 MB/archivo, máx. 10 archivos / 40 MB totales).
   - Extrae PDF página a página marcando `suspected_scanned_pages` (`< 30` chars), DOCX con encabezados, párrafos y tablas Markdown, y TXT/MD con fallback `latin-1`.
   - Aplica sanitización PII antes de construir el contexto del grafo.
3. **Contratos Pydantic (`ai_service/app/schemas/curriculum_ingest.py`)**:
   - `CurriculumIngestRequest`, `CurriculumIngestResponse`, `CurriculumSeedSchema` espejo 1:1 (`extra="forbid"`, validación de códigos `^[A-Z0-9][A-Z0-9_-]+$`, `scaffolding_rules` con claves `support|core|plus`, sin auto-reciclaje), `ExtractionSummarySchema` y `ExtractedFileSummarySchema`.
4. **Grafo LangGraph (`ai_service/app/graphs/curriculum_ingestor/`)**:
   - Módulos: `state.py`, `prompts.py` (`PROMPT_VERSION = "curr_ingest_v1.0"`), `guardrails.py`, `mock_generator.py`, `nodes.py`, `pipeline.py`.
   - Flujo: `extract_and_sanitize` → `chunk_and_index` (map-reduce si el texto supera el umbral de documentos largos) → `structure_curriculum` (LLM ZDR o `mock_generator`) → `validate_seed_schema` (validación Pydantic + guardrails pedagógicos de inglés británico, cero PII y preservación de códigos en modo actualización, con reintento acotado `MAX_RETRIES = 2`).
5. **Endpoint interno (`ai_service/app/api/v1/endpoints/homework.py`)**:
   - `POST /internal/homework/curriculum/ingest` (y alias `/internal/v1/homework/curriculum/ingest`), protegido por `verify_internal_api_key`.

### 2.2. Backend (`backend/`) — `HW-BE-07` & `HW-DATA-02`
1. **Persistencia y migración Alembic (`008_create_curriculum_ingestion_jobs.py`, `app/homework/models.py`)**:
   - Nueva tabla `curriculum_ingestion_jobs` con estados `queued | processing | ready_for_review | published | failed` y modo `create | update`, `source_files_meta`, `draft_json`, `extraction_summary_json`, `warnings_json`, `validation_errors_json`, `publish_report_json`, `model_used`, `prompt_version`, `error_message` y timestamps.
2. **Cliente IA y tarea Celery (`app/homework/ai_client.py`, `app/homework/tasks.py`)**:
   - Método `ingest_curriculum(..., timeout=120.0)` con trazabilidad `BE-14` (`operation_type="curriculum_ingestion"`).
   - Tarea Celery `process_curriculum_ingestion_job_task` con borrado obligatorio de archivos temporales en bloque `finally` (tanto en éxito como en error).
   - Añadida `python-multipart` en `requirements.txt` y `pyproject.toml`.
3. **Servicio y esquemas (`app/homework/ingestion_service.py`, `app/homework/ingestion_schemas.py`)**:
   - Gestión del ciclo de vida del job, cálculo de diff en vivo contra BD (`CurriculumIngestionDiffSchema`), protección de códigos ya publicados en BD, publicación idempotente vía `load_curriculum_seed()`, importación JSON directa con `dry_run` y exportación `CurriculumSeedSchema` desde BD.
4. **Endpoints REST (`app/homework/routers.py` — estrictamente `ADMIN`)**:
   - `POST /api/v1/homework/curriculum/ingest` (`202 Accepted`, `multipart/form-data`)
   - `GET /api/v1/homework/curriculum/ingest` (`200 OK`)
   - `GET /api/v1/homework/curriculum/ingest/{job_id}` (`200 OK`)
   - `PATCH /api/v1/homework/curriculum/ingest/{job_id}` (`200 OK`)
   - `POST /api/v1/homework/curriculum/ingest/{job_id}/publish` (`200 OK`)
   - `POST /api/v1/homework/curriculum/import-json` (`200 OK`)
   - `GET /api/v1/homework/curriculum/profiles/{profile_id}/export-json` (`200 OK`)
5. **CLI Técnico (`app/homework/seeds/ingest_cli.py`)**:
   - Soporta `--source-dir`, `--file path:role`, `--profile-code`, `--profile-name`, `--age-min`, `--age-max`, `--cefr`, `--out`, `--load`, `--merge-existing`, `--export-profile` y `--mock`.

### 2.3. Frontend (`frontend/src/features/curriculum/`) — `HW-FE-04`
1. **Ruta y navegación (`AppRoutes.tsx`, `Sidebar.tsx`, `Navbar.tsx`)**:
   - Ruta `ADMIN`-only `/curriculum` → `CurriculumManagementPage` y acceso **`Currículos y Booklets`** bajo *Administración*.
2. **Componentes y cliente tipado**:
   - `types/curriculumIngest.ts`, `api/curriculumAdminApi.ts` (0 `any`).
   - `pages/CurriculumManagementPage.tsx`: catálogo de perfiles cargados, acciones **`Exportar JSON`**, **`Actualizar con nuevos materiales`**, **`Importar JSON`**, **`Cargar Booklet / Planificación con IA`** e historial de **`Importaciones recientes`**.
   - `components/CurriculumUploadModal.tsx`: drag & drop multi-archivo, asignación de rol por documento y metadatos del perfil (con código bloqueado en modo actualización).
   - `components/IngestionProgressBanner.tsx`: polling cada 2 s hasta `ready_for_review` o `failed`.
   - `components/CurriculumDraftEditor.tsx`: alertas de páginas escaneadas/warnings, edición visual de unidades e ítems, badges `En BD` en códigos existentes, pestaña `JSON avanzado` y publicación con modal de diff previo (`+creados ~actualizados =sin cambios`).
   - `components/CurriculumJsonImportModal.tsx`: carga directa de JSON con simulación `Dry-Run`.

### 2.4. Pruebas y Documentación — `HW-QA-02`
- `ai_service/tests/unit/test_curriculum_ingestor.py`: 7 tests unitarios (extracción PDF/DOCX/TXT, detección de páginas escaneadas, redacción PII, grafo en modo `mock` y endpoint interno).
- `backend/tests/integration/test_curriculum_ingestion_api.py`: 5 tests de integración (RBAC `403` para `TEACHER`/`STUDENT`, ciclo completo `ingest` → borrado temporal `finally` → `PATCH` → `publish` → `export-json`, `import-json` `dry_run`, protección de códigos existentes y CLI `ingest_cli.py --mock`).
- `frontend/tests/homework.test.tsx`: cobertura de `HW-FE-04` (renderizado de `CurriculumManagementPage`, `CurriculumDraftEditor`, `CurriculumUploadModal` y restricción `ADMIN`-only).
- Manual de usuario y guías por rol actualizadas en `docs/MANUAL_DE_USUARIO.md` y `docs/guias/`.

---

## 3. Criterios de Aceptación

1. **Aislamiento RBAC**: `TEACHER` y `STUDENT` reciben `403 Forbidden` en todos los endpoints `/api/v1/homework/curriculum/ingest*`, `/import-json` y `/export-json`, y no ven `/curriculum` en el menú lateral.
2. **Privacidad ZDR y retención cero**: nombres reales de alumnos/docentes en guías `.docx` quedan redactados antes de enviarse al LLM y el directorio temporal de subida se elimina siempre tras el procesamiento.
3. **Compatibilidad 1:1 e idempotencia**: todo JSON generado (por CLI o Web) pasa `CurriculumSeedSchema` v1.0 y se publica vía `load_curriculum_seed()` sin borrar unidades/ítems existentes y preservando UUIDs.
4. **Calidad y verificación**: suites completas de `ai_service`, `backend` y `frontend` en verde, `mypy --strict` y `ruff` limpios en todos los archivos de la fase, y OpenAPI sincronizado en ambos servicios.
