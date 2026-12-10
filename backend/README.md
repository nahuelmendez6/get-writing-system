# Backend — Get Idiomas AI Writing System

Módulo central de backend para la plataforma académica y de evaluación de escritura con IA **Get Idiomas**.

## Requisitos Previos

- Python 3.12+
- Docker y Docker Compose
- PostgreSQL 16 (o servicio dockerizado)
- Redis 7 (o servicio dockerizado)

## Estructura del Módulo

```
backend/
├── app/
│   ├── main.py                  # Fábrica FastAPI, ciclo de vida y middlewares
│   ├── core/                    # Configuración, motor DB, modelos base, excepciones y logs
│   ├── api/v1/                  # Enrutador v1 y endpoints de salud
│   └── schemas/                 # Esquemas de validación Pydantic v2
├── alembic/                     # Migraciones asíncronas de base de datos
├── tests/                       # Pruebas unitarias y de integración
├── Dockerfile                   # Imagen ligera de producción (Python 3.12-slim)
└── pyproject.toml               # Dependencias y configuración de linters
```

## Configuración y Ejecución Local

1. **Crear entorno virtual e instalar dependencias:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

2. **Variables de entorno:**
   ```bash
   cp .env.example .env
   ```

3. **Ejecutar servidor de desarrollo y worker Celery (Deberes IA):**
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   celery -A app.core.celery_app:celery_app worker --loglevel=info
   ```

4. **Ejecutar suite de pruebas y cobertura:**
   ```bash
   pytest -v --cov=app
   ```

5. **Verificación de calidad de código:**
   ```bash
   ruff check .
   ruff format --check .
   mypy --strict app tests
   ```

## Endpoints Principales

- `GET /health`: Verificación básica de salud y estado de la base de datos en la raíz.
- `GET /api/v1/health`: Verificación de salud bajo el prefijo API v1.
- `GET /api/v1/rubrics`: Listado de rúbricas con filtrado por nivel CEFR (`?level=B2`) y paginación.
- `GET /api/v1/rubrics/{id}`: Detalle completo de rúbrica con criterios y descriptores de banda.
- `POST /api/v1/rubrics`: Creación de rúbrica con criterios anidados.
- `POST /api/v1/rubrics/{id}/criteria`: Adición de un criterio a una rúbrica existente.
- `GET /api/v1/homework/session/{token}`: Carga de sesión semanal del alumno mediante enlace mágico (cero PII, sin respuestas ni `learning_band`).
- `GET /api/v1/homework/my-session`: Carga de sesión semanal para alumnos autenticados vía JWT (`STUDENT`).
- `POST /api/v1/homework/session/{token}/answer`: Evaluación determinista de respuestas (0 llamadas LLM, `< 100 ms`), persistencia de intentos y actualización de estrellas/rachas/insignias mediante enlace semanal.
- `POST /api/v1/homework/my-session/answer`: Equivalente autenticado vía JWT (`STUDENT`) para envío y evaluación determinista de respuestas.
- `POST /api/v1/homework/curriculum/ingest`, `GET /api/v1/homework/curriculum/ingest`, `GET|PATCH /api/v1/homework/curriculum/ingest/{job_id}`, `POST /api/v1/homework/curriculum/ingest/{job_id}/publish`: Flujo asíncrono de ingesta curricular asistida por IA con revisión visual y publicación idempotente (`ADMIN` únicamente).
- `POST /api/v1/homework/curriculum/import-json` y `GET /api/v1/homework/curriculum/profiles/{profile_id}/export-json`: Importación directa con `dry_run` y exportación en formato `CurriculumSeedSchema v1.0` (`ADMIN` únicamente).
- Documentación interactiva Swagger: `http://localhost:8000/docs`
- Documentación ReDoc: `http://localhost:8000/redoc`

## CLI de Ingesta Curricular (`HW-DATA-02` / `HW-AI-04`)

Para generar o actualizar un seed curricular JSON desde materiales locales (`.pdf`, `.docx`, `.txt`, `.md`):

```bash
python -m app.homework.seeds.ingest_cli \
  --source-dir ../docs/curriculum-sources/get3 \
  --profile-code GET_3 \
  --profile-name "GET 3 (A1 Movers)" \
  --age-min 8 --age-max 10 --cefr A1 \
  --out app/homework/seeds/get3_curriculum.json \
  --mock
```

Usa `--load` para persistir directamente vía `load_curriculum_seed()`, `--merge-existing <ruta.json>` para actualizar preservando códigos existentes y `--export-profile <CODE> --out <ruta.json>` para exportar un perfil desde BD.
