# AI Service — Get Idiomas Writing Evaluation

Microservicio especializado en la evaluación automática de redacciones académicas de inglés (CEFR B2 First y C1 Advanced) mediante pipelines orquestados con **LangGraph**.

## Arquitectura del Servicio

El servicio implementa un grafo de estado dirigido (`StateGraph`) estructurado en 7 nodos principales:

```
[START]
   │
   ▼
[context_prep_node]      # Anonimización PII, recuento de palabras y carga de directrices B2/C1
   │
   ▼
[writing_analysis_node]  # Detección de fallos ortográficos, gramaticales y léxicos con offsets
   │
   ▼
[exemplar_gen_node]      # Generación de reescritura ejemplar Banda 5
   │
   ▼
[rubric_eval_node]       # Evaluación 4 bandas Cambridge (0-5), nota interna (0-10) y longitud
   │
   ▼
[feedback_gen_node]      # Síntesis pedagógica en español: fortalezas, mejoras y 3 consejos
   │
   ▼
[ai_detector_node]       # Detección de patrones sintéticos y alerta de autoría por IA
   │
   ▼
[validator_node]         # Validación estricta con Pydantic v2 y control de reintentos
   │
   ├── (Si falla y reintentos < 2) ──► [writing_analysis_node]
   │
   └── (Si es válido o reintentos >= 2) ──► [END]
```

## Políticas de Privacidad y ZDR

- **Zero Data Retention (ZDR)**: Forzado por defecto (`ENFORCE_ZDR=true`). Las redacciones no se utilizan para reentrenar modelos fundacionales.
- **Anonimización PII**: Eliminación automática de direcciones de correo y teléfonos antes de la evaluación.

## Endpoints

- `GET /health`: Verificación de salud y estado de la política ZDR.
- `POST /internal/v1/evaluate`: Ejecución completa del pipeline LangGraph sobre la redacción.
- `POST /internal/homework/generate` (y `/internal/v1/homework/generate`): Generación de packs de deberes inteligentes (`homework_generator_graph`, `PROMPT_VERSION = "hw_gen_v1.0"`) protegida con `X-Internal-API-Key`, guardrails pedagógicos, máximo 2 reintentos y trazabilidad de coste `BE-14` en EUR/USD.
- `POST /internal/homework/family-summary` (y `/internal/v1/homework/family-summary`): Generación de resúmenes semanales en castellano para familias (`family_summary_graph`, `PROMPT_VERSION = "fam_sum_v1.0"`).
- `POST /internal/homework/curriculum/ingest` (y `/internal/v1/homework/curriculum/ingest`): Extracción e ingesta estructurada de booklets PDF/DOCX/TXT/MD (`curriculum_ingestor_graph`, `PROMPT_VERSION = "curr_ingest_v1.0"`, modelo dedicado `INGEST_LLM_MODEL_NAME`) devolviendo `CurriculumSeedSchema v1.0`, diagnóstico de páginas escaneadas, redacción PII/ZDR y `token_usage` (`BE-14`).
- `GET /docs`: Documentación interactiva Swagger UI.

## Grafo de Deberes Inteligentes (`homework_generator_graph`)

Aislado en `ai_service/app/graphs/homework_generator/` sin alterar el módulo de Writing:

```
[START]
   │
   ▼
[prepare_syllabus_context]  # Sanitiza PII, arma prompt versionado (hw_gen_v1.0) solo con currículo activo
   │
   ▼
[generate_pack]             # Invocación ZDR (gemini/openai/mock) + acumulado de tokens/coste EUR (BE-14)
   │
   ▼
[deterministic_validator]   # Validación sin LLM: códigos, arquetipos permitidos, mezcla 70/30, duplicados, edad
   │
   ├── (Fallo y reintentos <= 2) ──► [generate_pack]
   ▼
[pedagogical_guardrail]     # Seguridad infantil, inglés británico, mustn't vs don't have to, Movers Part 5, bandas
   │
   ├── (Fallo y reintentos <= 2) ──► [generate_pack]
   └── (Aprobado o reintentos agotados) ──► [END]
```

### Grafo `family_summary_graph` (`POST /internal/homework/family-summary` — HW-AI-03)

- **Prompt versionado (`fam_sum_v1.0`)**: Genera 4 bloques estructurados en castellano (`what_we_worked_on`, `effort_and_consistency`, `strengths_and_next_steps`, `home_tip_2min`) para lectura móvil en `< 40 s` (`<= 180` palabras).
- **Guardrails & ZDR**: Tono cálido sin culpa (incluso con 0 días practicados), cero mención de `learning_band`, cero PII duro, fidelidad estricta a `days_practiced` y `friday_quiz_score` (`None` nunca inventa notas), reintentos acotados (`MAX_RETRIES = 2`) y reporte `BE-14` (`token_usage`).

### Grafo `curriculum_ingestor_graph` (`POST /internal/homework/curriculum/ingest` — HW-AI-04)

- **Extracción y ZDR (`app/core/document_extractor.py`)**: Soporta `.pdf` (`pypdf`), `.docx` (`python-docx`, párrafos y tablas Markdown) y `.txt`/`.md` (máx. 15 MB/archivo, 10 archivos / 40 MB totales), detecta páginas potencialmente escaneadas (`< 30` chars) y aplica `PIISanitizer` antes de invocar al LLM.
- **Pipeline (`app/graphs/curriculum_ingestor/`)**: `extract_and_sanitize` → `chunk_and_index` (map-reduce para booklets largos) → `structure_curriculum` (`INGEST_LLM_MODEL_NAME`, `curr_ingest_v1.0` o modo `mock`) → `validate_seed_schema` (contrato estricto `CurriculumSeedSchema v1.0`, inglés británico, preservación de códigos existentes y reintentos acotados).

## Ejecución Local y Pruebas

```bash
cd ai_service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e ".[dev]"

# Ejecutar tests y cobertura
pytest -v --cov=app

# Verificaciones estáticas
ruff check .
ruff format --check .
mypy --strict app tests

# Benchmark pedagógico de calibración GET 3 (HW-QA-01)
python evals/run_homework_benchmark.py --provider mock --output-dir evals/reports --strict-exit
```
