# Implementation Report: HW-AI-04 — Automatización Dual de Carga Curricular (CLI + Web)

## 1. Metadata
- **Task ID**: `HW-AI-04` *(incluye sub-fases `HW-AI-04`, `HW-BE-07`, `HW-DATA-02`, `HW-FE-04`, `HW-QA-02`)*
- **Date**: `2026-12-10`
- **Status**: `COMPLETED`
- **Branch**: `homework_agent_branch`
- **Spec**: `tasks/HW-AI-04/task_spec.md`
- **Plan**: `docs/backlog/curriculum-ingestion-plan.md`

---

## 2. Implemented Components

### 2.1. AI Service (`ai_service/`)
- `ai_service/app/core/document_extractor.py`: Extractor de documentos `.pdf` (`pypdf`), `.docx` (`python-docx`, párrafos y tablas Markdown) y `.txt`/`.md`, con límites defensivos (15 MB/archivo, 10 archivos / 40 MB totales), detección de páginas potencialmente escaneadas (`< 30` chars) y redacción PII.
- `ai_service/app/schemas/curriculum_ingest.py`: Contratos Pydantic v2 estrictos (`CurriculumIngestRequest`, `CurriculumIngestResponse`, espejo 1:1 de `CurriculumSeedSchema v1.0`, `ExtractionSummarySchema`).
- `ai_service/app/graphs/curriculum_ingestor/`: Pipeline LangGraph completo (`state.py`, `prompts.py` con `curr_ingest_v1.0`, `guardrails.py`, `mock_generator.py`, `nodes.py`, `pipeline.py`) con soporte map-reduce para booklets extensos y reintento acotado ante fallos de contrato.
- `ai_service/app/api/v1/endpoints/homework.py`: Endpoint interno `POST /internal/homework/curriculum/ingest` (y alias `/internal/v1/homework/curriculum/ingest`) protegido por `verify_internal_api_key`.
- `ai_service/app/core/config.py`, `ai_service/app/core/token_counter.py`, `ai_service/app/core/exceptions.py`, `ai_service/requirements.txt`, `ai_service/pyproject.toml`, `ai_service/.env.example`: Configuración `INGEST_LLM_MODEL_NAME`, dependencias `pypdf` y `python-docx`, y rate cards actualizadas.

### 2.2. Backend & CLI (`backend/`)
- `backend/alembic/versions/008_create_curriculum_ingestion_jobs.py` & `backend/app/homework/models.py`: Migración reversible y modelo `CurriculumIngestionJob` (`queued | processing | ready_for_review | published | failed`, `create | update`).
- `backend/app/homework/ingestion_schemas.py` & `backend/app/homework/ingestion_service.py`: Contratos y lógica de creación de job, limpieza temporal garantizada en `finally`, validación en vivo con diff contra BD (`CurriculumIngestionDiffSchema`), publicación idempotente vía `load_curriculum_seed()`, importación JSON (`dry_run`) y exportación JSON desde BD.
- `backend/app/homework/ai_client.py` & `backend/app/homework/tasks.py`: Cliente HTTP interno `ingest_curriculum()` con registro `BE-14` (`operation_type="curriculum_ingestion"`) y tarea Celery `process_curriculum_ingestion_job_task`.
- `backend/app/homework/routers.py`: 7 endpoints REST estrictamente `ADMIN` bajo `/api/v1/homework/curriculum/*`.
- `backend/app/homework/seeds/ingest_cli.py`: Camino 1 CLI técnico con `--source-dir`, `--file`, `--out`, `--load`, `--merge-existing`, `--export-profile` y `--mock`.
- `backend/requirements.txt`, `backend/pyproject.toml`, `docker-compose.yml`, `.env.example`: Dependencia `python-multipart` y configuración de entorno.

### 2.3. Frontend (`frontend/`)
- `frontend/src/features/curriculum/types/curriculumIngest.ts` & `api/curriculumAdminApi.ts`: Tipos TypeScript estrictos (0 `any`) y cliente HTTP autenticado para los 7 endpoints.
- `frontend/src/features/curriculum/pages/CurriculumManagementPage.tsx`: Pantalla principal `/curriculum` con listado de perfiles, botones `Exportar JSON`, `Actualizar con nuevos materiales`, `Importar JSON`, `Cargar Booklet / Planificación con IA` e historial de importaciones recientes.
- `frontend/src/features/curriculum/components/`: `CurriculumUploadModal.tsx`, `IngestionProgressBanner.tsx`, `CurriculumDraftEditor.tsx` (editor visual + `JSON avanzado` + protección `En BD` + modal diff) y `CurriculumJsonImportModal.tsx`.
- `frontend/src/routes/AppRoutes.tsx`, `Sidebar.tsx`, `Navbar.tsx`: Ruta `ADMIN`-only `/curriculum` y entrada **`Currículos y Booklets`**.

---

## 3. Verification Results
- **`ai_service`**: `138 passed` en `pytest` (incluyendo `7/7` en `tests/unit/test_curriculum_ingestor.py`), `ruff check` limpio en todos los archivos nuevos/modificados y `mypy --strict app tests/unit/test_curriculum_ingestor.py` sin errores (77 archivos).
- **`backend`**: `103 passed` en `pytest` (incluyendo `5/5` en `tests/integration/test_curriculum_ingestion_api.py`), `ruff check`, `ruff format --check` y `mypy --strict app tests` sin errores (89 archivos).
- **`frontend`**: `21/21` tests passing (`npm test`, incluyendo prueba `HW-FE-04`) y build de producción limpio (`tsc -b && vite build`).
