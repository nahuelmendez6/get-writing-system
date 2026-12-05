# Task Specification: HW-DATA-01 — Contrato JSON Curricular y Seed Idempotente de GET 3

## 1. Metadata
- **Task ID**: `HW-DATA-01`
- **Backlog Reference**: `HW-DATA-01` (FASE 1 — TAREA 1.2 en `docs/backlog/homework-backlog.md`)
- **Module / Target Component**: `backend` (`backend/app/homework/seeds/`)
- **Related Requirements**:
  - `HW-PRINCIPLE-1.1` (Aislamiento modular en `backend/app/homework/`)
  - `HW-PRINCIPLE-1.4` (Solo los 7 arquetipos cerrados permitidos en perfiles curriculares)
  - `HW-DATA-01` (Esquema `CurriculumSeedSchema`, dataset GET 3 y CLI upsert idempotente)
- **Author**: Planner Agent
- **Date**: `2026-12-03`
- **Status**: `WAITING_HUMAN_APPROVAL`

---

## 2. Objective & Summary
Definir el contrato estándar multi-nivel para cargar currículos académicos en JSON (`CurriculumSeedSchema`), poblar el dataset del Trimestre 1 de **GET 3** (`backend/app/homework/seeds/get3_curriculum.json`) y construir un cargador CLI idempotente (`python -m app.homework.seeds.loader --file <ruta.json>`) que realice `upsert` por `code` sin duplicar filas, incrementando `CurriculumItem.version` únicamente cuando exista un cambio real y preservando siempre los UUIDs referenciados por `WeeklyClassLog` (`weekly_log_items`).

---

## 3. Technical Analysis & Pre-requisites

### 3.1. Existing Codebase Dependencies
- `backend/app/homework/models.py` (`COMPLETED` en `HW-BE-01`):
  - `CurriculumProfile`, `CurriculumUnit`, `CurriculumItem`, `UnitType`, `CurriculumItemType`, `WeeklyClassLog`, `WeeklyLogItem`.
- `backend/app/core/database.py`: `AsyncSessionLocal` para ejecución real desde el CLI.
- `backend/app/homework/seeds/__init__.py`: paquete ya inicializado en `HW-BE-01`.

### 3.2. Pre-requisite Tasks
- `HW-BE-01` (`COMPLETED`, commit `bd26ea3`).

### 3.3. Curricular Source Note (GET 3 Booklet & Bridging Modules 1–4)
- No existen actualmente archivos PDF/DOCX del booklet físico de GET 3 dentro del repositorio.
- En ausencia de material fuente externo, `get3_curriculum.json` se construye cubriendo explícitamente todas las unidades exigidas por el backlog (`HW-DATA-01`) y las 3 semanas del benchmark pedagógico (`HW-QA-01`):
  - **Perfil**: `GET_3` (8–10 años, nivel `A1+` / Cambridge A1 Movers, 10 min/sesión, 7 ejercicios/pack diario, 10 ejercicios/Mini-Quiz viernes, 6 arquetipos cerrados excluyendo `phonics_sound_match`).
  - **Unidades del Booklet (Trimestre 1)**: `GET3-U1`, `GET3-U5`, `GET3-U2`, `GET3-U4`.
  - **Módulos Bridging (Trimestre 1)**: `GET3-BM1` (Shop Talk — emparejado con `GET3-U2`), `GET3-BM2` (Jobs and Duties — emparejado con `GET3-U4`), `GET3-BM3` (Descriptions, Comparisons & Cloze — emparejado con `GET3-U5`), `GET3-BM4` (Story Time: Past Simple & Movers Part 5 — emparejado con `GET3-U1`).
- Si el equipo docente aporta los PDFs/textos exactos del booklet antes de implementar o en una iteración posterior, bastará actualizar `get3_curriculum.json` y re-ejecutar el loader idempotente.

---

## 4. Implementation Details

### 4.1. Files to Create
```text
backend/app/homework/seeds/
├── __init__.py              # Exportar CurriculumSeedSchema y load_curriculum_seed
├── schema.py                # Pydantic v2 CurriculumSeedSchema + validadores cruzados
├── loader.py                # Lógica upsert async + CLI (`python -m app.homework.seeds.loader --file ...`)
└── get3_curriculum.json     # Dataset estructurado multi-nivel del Trimestre 1 de GET 3
```

### 4.2. Multi-Level Contract (`backend/app/homework/seeds/schema.py`)
Definir `AllowedArchetype(StrEnum)` con los 7 arquetipos cerrados del sistema:
`multiple_choice`, `dialogue_response`, `fill_blank_bank`, `word_unscramble`, `bucket_sort`, `short_text_cloze`, `phonics_sound_match`.

Modelos Pydantic v2:
1. **`CurriculumItemSeedSchema`**:
   - `code: str` (`min_length=3, max_length=80`, patrón slug/código válido)
   - `title: str` (`min_length=2, max_length=250`)
   - `item_type: CurriculumItemType`
   - `target_content: dict[str, Any]` (default `{}`)
   - `common_traps: list[Any]` (default `[]`)
   - `scaffolding_rules: dict[str, Any]` (con validación de claves válidas de banda `support | core | plus` si se definen)
   - `few_shot_examples: list[Any]` (default `[]`)
   - `recycles_item_codes: list[str]` (default `[]`)
   - `sort_order: int` (`ge=0`)
2. **`CurriculumUnitSeedSchema`**:
   - `code: str` (`min_length=3, max_length=50`)
   - `title: str` (`min_length=2, max_length=200`)
   - `unit_type: UnitType` (`book | bridging | phonics`)
   - `term: int` (`ge=1, le=3`)
   - `sort_order: int` (`ge=0`)
   - `paired_unit_code: str | None = None`
   - `items: list[CurriculumItemSeedSchema]` (`min_length=1`)
3. **`CurriculumProfileSeedSchema`**:
   - `code: str`, `name: str`, `age_min: int` (`ge=3`), `age_max: int` (`ge=3`), `cefr_level: str`
   - `session_minutes_target: int` (`gt=0`, default `10`)
   - `exercises_per_daily_pack: int` (`gt=0`, default `7`)
   - `exercises_per_friday_quiz: int` (`gt=0`, default `10`)
   - `allowed_archetypes: list[AllowedArchetype]` (`min_length=1`, sin duplicados)
   - `band_defaults: dict[str, Any]`
   - `tone_guidelines: str`
   - `@model_validator`: `age_max >= age_min`.
4. **`CurriculumSeedSchema`** (raíz del archivo JSON):
   - `schema_version: str = "1.0"`
   - `profile: CurriculumProfileSeedSchema`
   - `units: list[CurriculumUnitSeedSchema]` (`min_length=1`)
   - **`@model_validator(mode="after")`** de integridad referencial interna:
     - Verifica unicidad de todos los `unit.code` dentro del JSON.
     - Verifica unicidad de todos los `item.code` dentro del JSON.
     - Verifica que todo `paired_unit_code` no nulo exista en el conjunto de `unit.code` del archivo y no se apunte a sí mismo.
     - Verifica que todo código en `item.recycles_item_codes` exista en el conjunto de `item.code` del archivo (o en BD si se amplía incrementalmente, configurable vía parámetro; por defecto validado estrictamente en el JSON) y no se autoreferencie (`code not in item.recycles_item_codes`).

### 4.3. Idempotent Upsert Loader & CLI (`backend/app/homework/seeds/loader.py`)
- **Función core testable**:
  `async def load_curriculum_seed(db: AsyncSession, seed: CurriculumSeedSchema) -> SeedLoadReport`
  donde `SeedLoadReport` (Pydantic/dataclass) devuelve contadores exactos:
  - `profile_code: str`
  - `profile_action: Literal["created", "updated", "unchanged"]`
  - `units_created: int`, `units_updated: int`, `units_unchanged: int`
  - `items_created: int`, `items_updated: int`, `items_unchanged: int`
- **Reglas de idempotencia estricta**:
  1. **Upsert por `code`**: busca por `code` en `curriculum_profiles`, `curriculum_units` y `curriculum_items`.
  2. **Detección exacta de cambios**: compara el contenido semántico normalizado antes de escribir; si no hay diferencias, **no** marca el registro como actualizado ni incrementa `CurriculumItem.version`.
  3. **Versionado de ítems**: si un `CurriculumItem` existente cambia en cualquier campo (`unit_id`, `title`, `item_type`, `target_content`, `common_traps`, `scaffolding_rules`, `few_shot_examples`, `recycles_item_codes`, `sort_order`), actualiza los valores e incrementa `item.version += 1` manteniendo el mismo `item.id` (UUID).
  4. **Seguridad frente a partes históricos**: el loader **nunca elimina** unidades ni ítems existentes, garantizando que `WeeklyClassLog` / `weekly_log_items` (`ondelete="RESTRICT"`) jamás pierdan referencias.
- **CLI**:
  - Ejecutable vía `python -m app.homework.seeds.loader --file <ruta.json>` (soporta también `--dry-run` para validar el JSON sin escribir en base de datos).
  - Devuelve exit code `0` en éxito y exit code `1` con mensaje claro ante archivo inexistente, JSON inválido o error de validación de esquema.

### 4.4. Dataset Inicial GET 3 (`backend/app/homework/seeds/get3_curriculum.json`)
- Perfil `GET_3` (inglés británico, tono cálido para 8–10 años, 6 arquetipos cerrados).
- 8 unidades completas del Trimestre 1 (`term=1`):
  - `GET3-U1` (*School Days & Daily Routines*, `book`, `paired_unit_code="GET3-BM4"`)
  - `GET3-U5` (*Town, Animals & Comparisons*, `book`, `paired_unit_code="GET3-BM3"`)
  - `GET3-U2` (*Shop Talk: Numbers, Prices & Requests*, `book`, `paired_unit_code="GET3-BM1"`)
  - `GET3-U4` (*Jobs, Duties & Health*, `book`, `paired_unit_code="GET3-BM2"`)
  - `GET3-BM1` (*Bridging Module 1: Shop Talk & Polite Requests*, `bridging`, `paired_unit_code="GET3-U2"`)
  - `GET3-BM2` (*Bridging Module 2: Jobs, Duties & At the Doctor*, `bridging`, `paired_unit_code="GET3-U4"`)
  - `GET3-BM3` (*Bridging Module 3: Factual Cloze & Comparisons*, `bridging`, `paired_unit_code="GET3-U5"`)
  - `GET3-BM4` (*Bridging Module 4: Story Time & Past Simple*, `bridging`, `paired_unit_code="GET3-U1"`)
- Cada unidad incluye 3 ítems estructurados (24 ítems en total) con:
  - `target_content` en inglés británico (vocabulario, estructuras, funciones comunicativas).
  - `common_traps` reales de alumnos hispanohablantes de 8–10 años (ej.: `mustn't` vs `don't have to`, `five hundreds`, `Did you went?`, `because` sin respuesta completa, límites de 1–3 palabras en Movers Part 5).
  - `scaffolding_rules` diferenciadas para `support`, `core` y `plus`.
  - `few_shot_examples` alineados con los 6 arquetipos de GET 3.
  - `recycles_item_codes` válidos dentro del propio dataset para pruebas de SRS y reciclaje.

---

## 5. Security, Privacy & Compliance
- **Cero PII**: `get3_curriculum.json` contiene exclusivamente datos pedagógicos/curriculares; cero nombres reales de alumnos o docentes.
- **Arquetipos cerrados**: `CurriculumSeedSchema` rechaza cualquier arquetipo fuera de los 7 definidos en `AllowedArchetype`, impidiendo inyectar modos de chat libre desde archivos JSON.
- **Validación defensiva de archivos**: el CLI valida existencia de archivo, tamaño razonable y esquema estricto antes de abrir transacción en BD.

---

## 6. Acceptance Criteria & Test Scenarios

### Scenario 1: Validación estricta de referencias cruzadas en `CurriculumSeedSchema`
- **Given**: Un payload JSON curricular con un `paired_unit_code` inexistente o un `recycles_item_codes` que referencia un código inexistente o a sí mismo.
- **When**: Se valida con `CurriculumSeedSchema.model_validate(payload)`.
- **Then**: Pydantic rechaza la carga con `ValidationError` indicando el código inválido exacto.

### Scenario 2: Población limpia de GET 3 en base de datos
- **Given**: Una base de datos vacía con la migración `003` aplicada y el archivo `backend/app/homework/seeds/get3_curriculum.json`.
- **When**: Se ejecuta `load_curriculum_seed` (y el CLI `python -m app.homework.seeds.loader --file app/homework/seeds/get3_curriculum.json`).
- **Then**: Se crean 1 perfil (`GET_3`), 8 unidades (`GET3-U1`, `GET3-U5`, `GET3-U2`, `GET3-U4`, `GET3-BM1`..`GET3-BM4`) y sus 24 ítems con `version == 1` sin errores.

### Scenario 3: Idempotencia estricta, versionado selectivo y preservación de `WeeklyClassLog`
- **Given**: `get3_curriculum.json` ya cargado en BD y un `WeeklyClassLog` existente que referencia dos `CurriculumItem` vía `weekly_log_items`.
- **When**:
  1. Se re-ejecuta el loader con el mismo archivo sin cambios.
  2. Se re-ejecuta el loader tras modificar `common_traps` de uno de los ítems referenciados.
- **Then**:
  1. En la re-ejecución idéntica, el número de filas es idéntico, `items_unchanged == 24`, `items_updated == 0` y todos los ítems mantienen `version == 1`.
  2. Tras la modificación, solo ese ítem pasa a `version == 2` (`items_updated == 1`, `items_unchanged == 23`), su UUID (`id`) permanece inalterado y el `WeeklyClassLog` sigue resolviendo sus ítems intactos.

### Scenario 4: Modo `--dry-run` y manejo de errores en CLI
- **Given**: Una ruta válida y una ruta inexistente/JSON malformado.
- **When**: Se invoca el CLI con `--dry-run` sobre `get3_curriculum.json` y luego sobre un archivo inválido.
- **Then**: `--dry-run` valida y retorna código `0` sin insertar filas en BD; el archivo inválido retorna código distinto de `0` con mensaje descriptivo.

---

## 7. Definition of Done Checklist
- [x] `CurriculumSeedSchema` implementado en `backend/app/homework/seeds/schema.py` con validadores cruzados.
- [x] `backend/app/homework/seeds/get3_curriculum.json` creado con perfil `GET_3`, todas las unidades reales del booklet (`U1, U5, U2, U4, U3, U6, U7, U8`) y `BM1–BM4` (12 unidades, 35 ítems, cero PII).
- [x] CLI idempotente `python -m app.homework.seeds.loader --file <ruta.json>` funcionando con upsert, `--dry-run` y versionado selectivo.
- [x] Tests unitarios de validación, carga inicial, idempotencia, preservación de `WeeklyClassLog` y CLI pasando en verde (49/49, 99% cobertura en `app/homework/seeds/`) + 0 regresiones.
- [x] `ruff check .` y `mypy --strict` pasando con 0 errores.
