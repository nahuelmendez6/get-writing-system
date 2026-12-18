"""Curriculum ingestion draft lifecycle, diffing, publishing & export (HW-BE-07).

Invariants:
- All persistence goes exclusively through ``load_curriculum_seed()`` (never deletes
  units/items, preserves UUIDs, bumps ``version`` only on semantic changes).
- Uploaded multipart binaries are NEVER stored in PostgreSQL/SQLite; they are staged
  temporarily under ``/tmp/get_ingest/<job_id>/`` and deleted unconditionally in a
  ``finally`` block once extraction completes (whether success or failure).
- Token consumption is recorded under ``operation_type="curriculum_ingestion"``.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.consumption import ConsumptionManager
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.logging import logger
from app.homework.ai_client import (
    CurriculumIngestAIClientProtocol,
    HomeworkAIServiceClient,
)
from app.homework.ingestion_schemas import (
    CurriculumDocumentInput,
    CurriculumDocumentRole,
    CurriculumIngestAIRequest,
    CurriculumIngestionDiffSchema,
    CurriculumIngestionJobDetailSchema,
    CurriculumIngestionJobSummarySchema,
    CurriculumIngestionPublishResponse,
    CurriculumJsonImportResponse,
    CurriculumProfileEditorResponse,
    CurriculumProfileManualUpdateResponse,
)
from app.homework.models import (
    CurriculumIngestionJob,
    CurriculumIngestionMode,
    CurriculumIngestionStatus,
    CurriculumItem,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkAttempt,
    StudentConceptMastery,
    TeacherAlert,
    WeeklyLogItem,
)
from app.homework.seasonal_taxonomy import (
    normalize_season_slug,
    normalize_seed_dict_seasonal_units,
)
from app.homework.seeds.loader import (
    ActionType,
    SeedLoadReport,
    _canonical_json,
    load_curriculum_seed,
)
from app.homework.seeds.schema import (
    AllowedArchetype,
    CurriculumItemSeedSchema,
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
    CurriculumUnitSeedSchema,
)
from app.homework.services import HomeworkCurriculumService
from app.models.academic import Course, User
from app.schemas.consumption import TokenUsageCreate

ALLOWED_EXTENSIONS: Final[frozenset[str]] = frozenset({".pdf", ".docx", ".txt", ".md"})
MAX_FILE_BYTES: Final[int] = 15 * 1024 * 1024  # 15 MB per file
MAX_FILES: Final[int] = 10
MAX_TOTAL_BYTES: Final[int] = 40 * 1024 * 1024  # 40 MB total per job
TEMP_INGEST_ROOT: Final[Path] = Path("/tmp/get_ingest")

_VALID_DOC_ROLES: Final[frozenset[str]] = frozenset(
    {"booklet", "bridging", "phonics", "teacher_guide", "syllabus", "other"}
)


def classify_document_role(filename: str) -> CurriculumDocumentRole:
    """Heuristically classify a curriculum document role from its filename."""
    lower = filename.lower()
    if "bridging" in lower or re.search(r"\bbm\s*\d+\b", lower):
        return "bridging"
    if "phonics" in lower or "jolly" in lower:
        return "phonics"
    if (
        "teacher" in lower
        or "guide" in lower
        or "guia" in lower
        or "guía" in lower
        or "plan" in lower
        or "monday" in lower
        or "tuesday" in lower
        or "wednesday" in lower
        or "thursday" in lower
        or "friday" in lower
        or lower.endswith(".docx")
    ):
        return "teacher_guide"
    if "syllabus" in lower or "programacion" in lower or "programación" in lower:
        return "syllabus"
    if (
        "booklet" in lower
        or "student" in lower
        or "workbook" in lower
        or lower.endswith(".pdf")
    ):
        return "booklet"
    return "other"


def _sanitize_staged_filename(index: int, filename: str) -> str:
    safe_base = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name).strip("._")
    if not safe_base:
        safe_base = f"doc_{index}.txt"
    return f"{index:02d}_{safe_base}"


def get_job_temp_dir(job_id: uuid.UUID) -> Path:
    return TEMP_INGEST_ROOT / str(job_id)


def cleanup_job_temp_dir(job_id: uuid.UUID) -> None:
    """Unconditionally delete temporary uploaded files for a job (Zero Retention)."""
    job_dir = get_job_temp_dir(job_id)
    if job_dir.exists():
        shutil.rmtree(job_dir, ignore_errors=True)
        logger.info(
            "Cleaned up temporary curriculum ingestion files",
            extra={"job_id": str(job_id)},
        )


def _infer_provider_from_model(model_name: str) -> str:
    lower = model_name.lower()
    if "mock" in lower:
        return "mock"
    if "gemini" in lower:
        return "gemini"
    if "claude" in lower:
        return "anthropic"
    return "openai"


def _format_validation_errors(exc: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
        for err in exc.errors()
    ]


def _extract_target_course_id(request_meta: dict[str, Any] | None) -> uuid.UUID | None:
    """Safely parse optional target_course_id stored in job.request_meta_json."""
    if not request_meta:
        return None
    raw = request_meta.get("target_course_id")
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except (ValueError, TypeError):
        return None


class CurriculumIngestionService:
    """Manage CurriculumIngestionJob lifecycle, diffing, publishing & export."""

    @staticmethod
    async def export_profile_as_seed_schema(
        db: AsyncSession,
        *,
        profile_id: uuid.UUID | None = None,
        profile_code: str | None = None,
    ) -> CurriculumSeedSchema:
        """Serialize a persisted CurriculumProfile back to CurriculumSeedSchema."""
        stmt = select(CurriculumProfile).options(
            selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
        )
        if profile_id is not None:
            stmt = stmt.where(CurriculumProfile.id == profile_id)
        elif profile_code is not None:
            stmt = stmt.where(CurriculumProfile.code == profile_code)
        else:
            raise BadRequestError("Debe indicarse profile_id o profile_code.")

        result = await db.execute(stmt)
        profile = result.scalar_one_or_none()
        if profile is None:
            raise NotFoundError("Perfil curricular no encontrado.")

        sorted_units = sorted(
            profile.units,
            key=lambda u: (u.term, u.sort_order, u.code),
        )
        if not sorted_units:
            raise BadRequestError(
                f"El perfil '{profile.code}' no contiene unidades curriculares "
                "para exportar."
            )

        unit_schemas: list[CurriculumUnitSeedSchema] = []
        for unit in sorted_units:
            sorted_items = sorted(unit.items, key=lambda i: (i.sort_order, i.code))
            if not sorted_items:
                continue
            item_schemas = [
                CurriculumItemSeedSchema(
                    code=item.code,
                    title=item.title,
                    item_type=item.item_type,
                    target_content=dict(item.target_content or {}),
                    common_traps=list(item.common_traps or []),
                    scaffolding_rules=dict(item.scaffolding_rules or {}),
                    few_shot_examples=list(item.few_shot_examples or []),
                    recycles_item_codes=list(item.recycles_item_codes or []),
                    sort_order=item.sort_order,
                )
                for item in sorted_items
            ]
            season_tag_val: str | None = normalize_season_slug(unit.season_tag)
            unit_schemas.append(
                CurriculumUnitSeedSchema(
                    code=unit.code,
                    title=unit.title,
                    unit_type=unit.unit_type,
                    term=unit.term,
                    season_tag=season_tag_val,
                    sort_order=unit.sort_order,
                    paired_unit_code=unit.paired_unit_code,
                    items=item_schemas,
                )
            )

        archetypes = [
            AllowedArchetype(str(a)) for a in (profile.allowed_archetypes or [])
        ]
        hint_lang_val: Any = (
            profile.hint_language
            if profile.hint_language in ("es", "en", "bilingual")
            else "es"
        )
        profile_schema = CurriculumProfileSeedSchema(
            code=profile.code,
            name=profile.name,
            age_min=profile.age_min,
            age_max=profile.age_max,
            cefr_level=profile.cefr_level,
            hint_language=hint_lang_val,
            session_minutes_target=profile.session_minutes_target,
            exercises_per_daily_pack=profile.exercises_per_daily_pack,
            exercises_per_friday_quiz=profile.exercises_per_friday_quiz,
            allowed_archetypes=archetypes,
            band_defaults=dict(profile.band_defaults or {}),
            tone_guidelines=profile.tone_guidelines or "",
        )
        return CurriculumSeedSchema.model_validate(
            {
                "schema_version": "1.0",
                "profile": profile_schema.model_dump(mode="json"),
                "units": [u.model_dump(mode="json") for u in unit_schemas],
            },
            context={"allow_external_recycle_codes": True},
        )

    @staticmethod
    async def _get_existing_codes_for_profile(
        db: AsyncSession,
        profile_code: str,
    ) -> tuple[
        CurriculumProfile | None, dict[str, CurriculumUnit], dict[str, CurriculumItem]
    ]:
        stmt = (
            select(CurriculumProfile)
            .where(CurriculumProfile.code == profile_code)
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
        )
        result = await db.execute(stmt)
        profile = result.scalar_one_or_none()
        if profile is None:
            return None, {}, {}

        units_by_code: dict[str, CurriculumUnit] = {}
        items_by_code: dict[str, CurriculumItem] = {}
        for unit in profile.units:
            units_by_code[unit.code] = unit
            for item in unit.items:
                items_by_code[item.code] = item
        return profile, units_by_code, items_by_code

    @classmethod
    async def compute_seed_diff(
        cls,
        db: AsyncSession,
        seed: CurriculumSeedSchema,
    ) -> CurriculumIngestionDiffSchema:
        """Compute simulated dry-run diff comparing seed against current DB."""
        (
            existing_profile,
            profile_units_by_code,
            profile_items_by_code,
        ) = await cls._get_existing_codes_for_profile(db, seed.profile.code)

        # Also check global unit/item codes in case any code belongs to another profile
        all_unit_codes = [u.code for u in seed.units]
        all_item_codes = [i.code for u in seed.units for i in u.items]

        unit_rows = await db.execute(
            select(CurriculumUnit).where(CurriculumUnit.code.in_(all_unit_codes))
        )
        global_units = {u.code: u for u in unit_rows.scalars().all()}

        item_rows = await db.execute(
            select(CurriculumItem).where(CurriculumItem.code.in_(all_item_codes))
        )
        global_items = {i.code: i for i in item_rows.scalars().all()}

        desired_archetypes = [a.value for a in seed.profile.allowed_archetypes]
        profile_action: ActionType
        if existing_profile is None:
            profile_action = "created"
        else:
            p_changed = (
                existing_profile.name != seed.profile.name
                or existing_profile.age_min != seed.profile.age_min
                or existing_profile.age_max != seed.profile.age_max
                or existing_profile.cefr_level != seed.profile.cefr_level
                or existing_profile.hint_language != seed.profile.hint_language
                or existing_profile.session_minutes_target
                != seed.profile.session_minutes_target
                or existing_profile.exercises_per_daily_pack
                != seed.profile.exercises_per_daily_pack
                or existing_profile.exercises_per_friday_quiz
                != seed.profile.exercises_per_friday_quiz
                or _canonical_json(existing_profile.allowed_archetypes)
                != _canonical_json(desired_archetypes)
                or _canonical_json(existing_profile.band_defaults)
                != _canonical_json(seed.profile.band_defaults)
                or existing_profile.tone_guidelines != seed.profile.tone_guidelines
            )
            profile_action = "updated" if p_changed else "unchanged"

        units_to_create = 0
        units_to_update = 0
        units_unchanged = 0
        items_to_create = 0
        items_to_update = 0
        items_unchanged = 0

        for u_seed in seed.units:
            ex_unit = global_units.get(u_seed.code)
            if ex_unit is None:
                units_to_create += 1
            else:
                u_changed = (
                    (
                        existing_profile is not None
                        and ex_unit.profile_id != existing_profile.id
                    )
                    or ex_unit.title != u_seed.title
                    or ex_unit.unit_type != u_seed.unit_type
                    or ex_unit.term != u_seed.term
                    or ex_unit.season_tag != u_seed.season_tag
                    or ex_unit.sort_order != u_seed.sort_order
                    or ex_unit.paired_unit_code != u_seed.paired_unit_code
                )
                if u_changed:
                    units_to_update += 1
                else:
                    units_unchanged += 1

            for i_seed in u_seed.items:
                ex_item = global_items.get(i_seed.code)
                if ex_item is None:
                    items_to_create += 1
                else:
                    i_changed = (
                        (ex_unit is not None and ex_item.unit_id != ex_unit.id)
                        or ex_item.title != i_seed.title
                        or ex_item.item_type != i_seed.item_type
                        or _canonical_json(ex_item.target_content)
                        != _canonical_json(i_seed.target_content)
                        or _canonical_json(ex_item.common_traps)
                        != _canonical_json(i_seed.common_traps)
                        or _canonical_json(ex_item.scaffolding_rules)
                        != _canonical_json(i_seed.scaffolding_rules)
                        or _canonical_json(ex_item.few_shot_examples)
                        != _canonical_json(i_seed.few_shot_examples)
                        or _canonical_json(ex_item.recycles_item_codes)
                        != _canonical_json(i_seed.recycles_item_codes)
                        or ex_item.sort_order != i_seed.sort_order
                    )
                    if i_changed:
                        items_to_update += 1
                    else:
                        items_unchanged += 1

        seed_unit_codes = set(all_unit_codes)
        seed_item_codes = set(all_item_codes)
        missing_units = sorted(set(profile_units_by_code.keys()) - seed_unit_codes)
        missing_items = sorted(set(profile_items_by_code.keys()) - seed_item_codes)

        return CurriculumIngestionDiffSchema(
            profile_code=seed.profile.code,
            profile_action=profile_action,
            units_to_create=units_to_create,
            units_to_update=units_to_update,
            units_unchanged=units_unchanged,
            items_to_create=items_to_create,
            items_to_update=items_to_update,
            items_unchanged=items_unchanged,
            existing_unit_codes=sorted(profile_units_by_code.keys()),
            existing_item_codes=sorted(profile_items_by_code.keys()),
            missing_existing_unit_codes=missing_units,
            missing_existing_item_codes=missing_items,
        )

    @classmethod
    async def create_ingestion_job(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        files_payload: list[tuple[str, bytes, CurriculumDocumentRole]],
        profile_meta: CurriculumProfileSeedSchema,
        mode: CurriculumIngestionMode | None = None,
        additional_instructions: str | None = None,
        use_mock: bool = False,
        course_id: uuid.UUID | None = None,
        ai_client: CurriculumIngestAIClientProtocol | None = None,
    ) -> CurriculumIngestionJobDetailSchema:
        """Validate uploads, stage temp files, create job, and dispatch processing."""
        if course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=course_id, current_user=current_user
            )

        if not files_payload:
            raise BadRequestError("Debes subir al menos 1 documento curricular.")
        if len(files_payload) > MAX_FILES:
            raise BadRequestError(
                f"Máximo {MAX_FILES} archivos permitidos por solicitud."
            )

        total_bytes = 0
        source_files_meta: list[dict[str, Any]] = []
        for idx, (filename, content, doc_role) in enumerate(files_payload):
            ext = Path(filename).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
                raise BadRequestError(
                    f"Extensión no permitida en '{filename}'. Permitidas: {allowed}."
                )
            size = len(content)
            if size == 0:
                raise BadRequestError(f"El archivo '{filename}' está vacío.")
            if size > MAX_FILE_BYTES:
                raise BadRequestError(
                    f"El archivo '{filename}' supera el máximo permitido de 15 MB."
                )
            total_bytes += size
            if total_bytes > MAX_TOTAL_BYTES:
                raise BadRequestError(
                    "El tamaño conjunto de los archivos supera el máximo de 40 MB."
                )
            if doc_role not in _VALID_DOC_ROLES:
                doc_role = classify_document_role(filename)
            source_files_meta.append(
                {
                    "filename": Path(filename).name,
                    "size_bytes": size,
                    "doc_role": doc_role,
                    "staged_name": _sanitize_staged_filename(idx, filename),
                }
            )

        # Auto-determine mode from DB if not forced
        existing_profile, _, _ = await cls._get_existing_codes_for_profile(
            db, profile_meta.code
        )
        effective_mode = mode or (
            CurriculumIngestionMode.UPDATE
            if existing_profile is not None
            else CurriculumIngestionMode.CREATE
        )

        request_meta: dict[str, Any] = {
            "profile": profile_meta.model_dump(mode="json"),
            "additional_instructions": (additional_instructions or "").strip() or None,
            "use_mock": use_mock,
        }
        if course_id is not None:
            request_meta["target_course_id"] = str(course_id)

        job = CurriculumIngestionJob(
            created_by=current_user.id,
            target_profile_code=profile_meta.code,
            mode=effective_mode,
            status=CurriculumIngestionStatus.QUEUED,
            source_files_meta=source_files_meta,
            request_meta_json=request_meta,
            warnings_json=[],
            validation_errors=[],
        )
        db.add(job)
        await db.flush()

        # Stage temporary files outside DB (purged in finally during processing)
        job_dir = get_job_temp_dir(job.id)
        try:
            job_dir.mkdir(parents=True, exist_ok=True)
            for meta, (_, content, _) in zip(
                source_files_meta, files_payload, strict=True
            ):
                (job_dir / str(meta["staged_name"])).write_bytes(content)
        except Exception as exc:
            cleanup_job_temp_dir(job.id)
            raise BadRequestError(
                f"No se pudieron almacenar temporalmente los archivos: {exc}"
            ) from exc

        await db.commit()
        await db.refresh(job)

        # Controlled eager fallback when eager mode or custom ai_client is injected
        if settings.CELERY_TASK_ALWAYS_EAGER or ai_client is not None:
            await cls.process_ingestion_job(db, job_id=job.id, ai_client=ai_client)
        else:
            cls._enqueue_celery_task(job.id)

        return await cls.get_job_detail(db, job_id=job.id)

    @staticmethod
    def _enqueue_celery_task(job_id: uuid.UUID) -> None:
        from app.homework.tasks import ingest_curriculum_documents

        try:
            ingest_curriculum_documents.delay(str(job_id))
        except Exception as exc:
            logger.error(
                "Failed to dispatch Celery task ingest_curriculum_documents",
                extra={"job_id": str(job_id), "error_type": type(exc).__name__},
            )
            raise

    @classmethod
    async def process_ingestion_job(
        cls,
        db: AsyncSession,
        *,
        job_id: uuid.UUID,
        ai_client: CurriculumIngestAIClientProtocol | None = None,
    ) -> dict[str, Any]:
        """Execute AI extraction + structuring and purge temp files in finally."""
        try:
            result = await db.execute(
                select(CurriculumIngestionJob).where(
                    CurriculumIngestionJob.id == job_id
                )
            )
            job = result.scalar_one_or_none()
            if job is None:
                return {"job_id": str(job_id), "status": "not_found"}

            job.status = CurriculumIngestionStatus.PROCESSING
            job.error_message = None
            await db.commit()

            job_dir = get_job_temp_dir(job.id)
            documents: list[CurriculumDocumentInput] = []
            for meta in job.source_files_meta:
                staged_name = str(meta.get("staged_name", ""))
                file_path = job_dir / staged_name
                if not file_path.exists():
                    raise FileNotFoundError(
                        "Archivo temporal no encontrado para el job: "
                        f"{meta.get('filename')}"
                    )
                raw_bytes = file_path.read_bytes()
                doc_role_raw = str(meta.get("doc_role", "other"))
                doc_role: CurriculumDocumentRole = (
                    doc_role_raw  # type: ignore[assignment]
                    if doc_role_raw in _VALID_DOC_ROLES
                    else "other"
                )
                documents.append(
                    CurriculumDocumentInput(
                        filename=str(meta["filename"]),
                        content_base64=base64.b64encode(raw_bytes).decode("ascii"),
                        doc_role=doc_role,
                    )
                )

            req_meta = dict(job.request_meta_json or {})
            profile_meta = CurriculumProfileSeedSchema.model_validate(
                req_meta["profile"]
            )

            existing_curriculum_dict: dict[str, Any] | None = None
            existing_profile, _, _ = await cls._get_existing_codes_for_profile(
                db, profile_meta.code
            )
            if existing_profile is not None:
                try:
                    existing_seed = await cls.export_profile_as_seed_schema(
                        db, profile_code=profile_meta.code
                    )
                    existing_curriculum_dict = existing_seed.model_dump(mode="json")
                except BadRequestError:
                    existing_curriculum_dict = None

            ai_request = CurriculumIngestAIRequest(
                profile=profile_meta,
                documents=documents,
                existing_curriculum_json=existing_curriculum_dict,
                additional_instructions=req_meta.get("additional_instructions"),
                use_mock=bool(req_meta.get("use_mock", False)),
            )

            client = ai_client or HomeworkAIServiceClient()
            ai_response = await client.ingest_curriculum(
                ai_request, timeout_seconds=120.0
            )

            # Record BE-14 token consumption under operation_type="curriculum_ingestion"
            usage = ai_response.token_usage
            try:
                await ConsumptionManager.record_usage(
                    db,
                    TokenUsageCreate(
                        submission_id=None,
                        operation_type="curriculum_ingestion",
                        provider=_infer_provider_from_model(ai_response.model_used),
                        model_name=ai_response.model_used,
                        prompt_tokens=usage.input_tokens,
                        completion_tokens=usage.output_tokens,
                        total_tokens=usage.total_tokens,
                        estimated_cost_usd=usage.estimated_cost_usd,
                        metadata_json={
                            "job_id": str(job.id),
                            "profile_code": profile_meta.code,
                            "mode": job.mode.value,
                            "prompt_version": ai_response.prompt_version,
                            "estimated_cost_eur": usage.estimated_cost_eur,
                            "files_count": len(documents),
                        },
                    ),
                )
            except Exception as exc:  # pragma: no cover - defensive observability log
                logger.warning(
                    "Failed to record BE-14 token usage for curriculum ingestion",
                    extra={"job_id": str(job.id), "error_type": type(exc).__name__},
                )

            draft_dict = normalize_seed_dict_seasonal_units(
                ai_response.seed_json.model_dump(mode="json")
            )
            validation_errors: list[str] = []
            try:
                validated_seed = CurriculumSeedSchema.model_validate(draft_dict)
                draft_dict = validated_seed.model_dump(mode="json")
            except ValidationError as exc:
                validation_errors = _format_validation_errors(exc)

            # Clean internal staged_name from source_files_meta once extracted
            clean_meta = [
                {
                    "filename": m.get("filename"),
                    "size_bytes": m.get("size_bytes"),
                    "doc_role": m.get("doc_role"),
                }
                for m in job.source_files_meta
            ]
            job.source_files_meta = clean_meta
            job.draft_json = draft_dict
            job.extraction_summary = ai_response.extraction_summary.model_dump(
                mode="json"
            )
            job.warnings_json = list(ai_response.warnings)
            job.validation_errors = validation_errors
            job.model_used = ai_response.model_used
            job.token_usage_json = ai_response.token_usage.model_dump(mode="json")
            job.status = CurriculumIngestionStatus.READY_FOR_REVIEW
            job.error_message = None
            await db.commit()

            return {
                "job_id": str(job.id),
                "status": job.status.value,
                "warnings_count": len(job.warnings_json),
            }
        except Exception as exc:
            logger.error(
                "Curriculum ingestion job failed",
                extra={"job_id": str(job_id), "error": str(exc)},
            )
            result = await db.execute(
                select(CurriculumIngestionJob).where(
                    CurriculumIngestionJob.id == job_id
                )
            )
            failed_job = result.scalar_one_or_none()
            if failed_job is not None:
                failed_job.status = CurriculumIngestionStatus.FAILED
                failed_job.error_message = str(exc)[:2000]
                await db.commit()
            return {"job_id": str(job_id), "status": "failed", "error": str(exc)}
        finally:
            # Zero retention: unconditionally purge temp files on success/failure
            cleanup_job_temp_dir(job_id)

    @classmethod
    async def list_jobs(
        cls,
        db: AsyncSession,
        *,
        limit: int = 30,
        course_id: uuid.UUID | None = None,
        current_user: User | None = None,
    ) -> list[CurriculumIngestionJobSummarySchema]:
        """List recent curriculum ingestion jobs newest first."""
        course_profile_code: str | None = None
        if course_id is not None:
            if current_user is not None:
                await HomeworkCurriculumService.assert_course_access(
                    db, course_id=course_id, current_user=current_user
                )
            course_result = await db.execute(
                select(Course)
                .where(Course.id == course_id)
                .options(selectinload(Course.curriculum_profile))
            )
            course = course_result.scalar_one_or_none()
            if course is None:
                raise NotFoundError(
                    "Curso no encontrado.",
                    details={"course_id": str(course_id)},
                )
            if course.curriculum_profile is not None:
                course_profile_code = course.curriculum_profile.code

        fetch_limit = max(limit * 5, 150) if course_id is not None else limit
        stmt = (
            select(CurriculumIngestionJob)
            .options(selectinload(CurriculumIngestionJob.creator))
            .order_by(CurriculumIngestionJob.created_at.desc())
            .limit(fetch_limit)
        )
        result = await db.execute(stmt)
        jobs = list(result.scalars().all())

        if course_id is not None:
            filtered: list[CurriculumIngestionJob] = []
            for j in jobs:
                j_course_id = _extract_target_course_id(j.request_meta_json)
                if j_course_id == course_id or (
                    course_profile_code is not None
                    and j.target_profile_code == course_profile_code
                ):
                    filtered.append(j)
                if len(filtered) >= limit:
                    break
            jobs = filtered

        return [
            CurriculumIngestionJobSummarySchema(
                id=j.id,
                created_by=j.created_by,
                created_by_name=j.creator.full_name if j.creator else None,
                target_profile_code=j.target_profile_code,
                target_course_id=_extract_target_course_id(j.request_meta_json),
                mode=j.mode,
                status=j.status,
                source_files_meta=[
                    {
                        "filename": m.get("filename"),
                        "size_bytes": m.get("size_bytes"),
                        "doc_role": m.get("doc_role"),
                    }
                    for m in (j.source_files_meta or [])
                ],
                warnings_count=len(j.warnings_json or []),
                validation_errors_count=len(j.validation_errors or []),
                model_used=j.model_used,
                error_message=j.error_message,
                created_at=j.created_at,
                updated_at=j.updated_at,
                published_at=j.published_at,
            )
            for j in jobs
        ]

    @classmethod
    async def get_job_detail(
        cls,
        db: AsyncSession,
        *,
        job_id: uuid.UUID,
    ) -> CurriculumIngestionJobDetailSchema:
        """Fetch job state, draft JSON, warnings, errors, and live simulated DB diff."""
        stmt = (
            select(CurriculumIngestionJob)
            .where(CurriculumIngestionJob.id == job_id)
            .options(selectinload(CurriculumIngestionJob.creator))
        )
        result = await db.execute(stmt)
        job = result.scalar_one_or_none()
        if job is None:
            raise NotFoundError("Trabajo de ingesta curricular no encontrado.")

        _, existing_units, existing_items = await cls._get_existing_codes_for_profile(
            db, job.target_profile_code
        )
        existing_unit_codes = sorted(existing_units.keys())
        existing_item_codes = sorted(existing_items.keys())

        diff_preview: CurriculumIngestionDiffSchema | None = None
        if job.draft_json is not None:
            try:
                parsed = CurriculumSeedSchema.model_validate(job.draft_json)
                diff_preview = await cls.compute_seed_diff(db, parsed)
            except ValidationError:
                diff_preview = None

        return CurriculumIngestionJobDetailSchema(
            id=job.id,
            created_by=job.created_by,
            created_by_name=job.creator.full_name if job.creator else None,
            target_profile_code=job.target_profile_code,
            target_course_id=_extract_target_course_id(job.request_meta_json),
            mode=job.mode,
            status=job.status,
            source_files_meta=[
                {
                    "filename": m.get("filename"),
                    "size_bytes": m.get("size_bytes"),
                    "doc_role": m.get("doc_role"),
                }
                for m in (job.source_files_meta or [])
            ],
            draft_json=job.draft_json,
            extraction_summary=job.extraction_summary,
            warnings_json=list(job.warnings_json or []),
            validation_errors=list(job.validation_errors or []),
            load_report_json=job.load_report_json,
            model_used=job.model_used,
            token_usage_json=job.token_usage_json,
            error_message=job.error_message,
            diff_preview=diff_preview,
            existing_unit_codes=existing_unit_codes,
            existing_item_codes=existing_item_codes,
            created_at=job.created_at,
            updated_at=job.updated_at,
            published_at=job.published_at,
        )

    @classmethod
    async def update_draft_and_validate(
        cls,
        db: AsyncSession,
        *,
        job_id: uuid.UUID,
        draft_json: dict[str, Any],
    ) -> CurriculumIngestionJobDetailSchema:
        """Persist web edits to draft_json, live-validate & recompute DB diff."""
        result = await db.execute(
            select(CurriculumIngestionJob).where(CurriculumIngestionJob.id == job_id)
        )
        job = result.scalar_one_or_none()
        if job is None:
            raise NotFoundError("Trabajo de ingesta curricular no encontrado.")
        if job.status == CurriculumIngestionStatus.PUBLISHED:
            raise ConflictError(
                "Este borrador ya fue publicado. Crea una nueva ingesta en "
                "modo actualización."
            )

        validation_errors: list[str] = []
        warnings = list(job.warnings_json or [])
        # Remove previous dynamic missing-code warning before re-evaluating
        warnings = [w for w in warnings if not w.startswith("[BD] ")]

        try:
            seed = CurriculumSeedSchema.model_validate(draft_json)
            diff = await cls.compute_seed_diff(db, seed)
            if diff.missing_existing_unit_codes:
                warnings.append(
                    "[BD] Unidades ya existentes en BD ausentes del borrador "
                    f"(no se borrarán, pero podrían quedar desalineadas): "
                    f"{', '.join(diff.missing_existing_unit_codes[:8])}."
                )
            if diff.missing_existing_item_codes:
                warnings.append(
                    "[BD] Ítems ya existentes en BD ausentes del borrador "
                    f"(no se borrarán, preserva sus códigos si los renombraste): "
                    f"{', '.join(diff.missing_existing_item_codes[:8])}."
                )
            job.target_profile_code = seed.profile.code
        except ValidationError as exc:
            validation_errors = _format_validation_errors(exc)

        job.draft_json = draft_json
        job.validation_errors = validation_errors
        job.warnings_json = warnings
        if job.status in {
            CurriculumIngestionStatus.QUEUED,
            CurriculumIngestionStatus.FAILED,
        }:
            job.status = CurriculumIngestionStatus.READY_FOR_REVIEW

        await db.commit()
        return await cls.get_job_detail(db, job_id=job.id)

    @classmethod
    async def publish_ingestion_job(
        cls,
        db: AsyncSession,
        *,
        job_id: uuid.UUID,
        course_id: uuid.UUID | None = None,
        current_user: User | None = None,
    ) -> CurriculumIngestionPublishResponse:
        """Validate draft_json, upsert via load_curriculum_seed(), and link course."""
        result = await db.execute(
            select(CurriculumIngestionJob).where(CurriculumIngestionJob.id == job_id)
        )
        job = result.scalar_one_or_none()
        if job is None:
            raise NotFoundError("Trabajo de ingesta curricular no encontrado.")
        if job.status == CurriculumIngestionStatus.PUBLISHED:
            raise ConflictError("Este borrador ya fue publicado en la base de datos.")
        if job.draft_json is None:
            raise BadRequestError("El borrador aún no tiene contenido para publicar.")

        effective_course_id = course_id or _extract_target_course_id(
            job.request_meta_json
        )
        explicit_course: Course | None = None
        if effective_course_id is not None:
            if current_user is not None:
                await HomeworkCurriculumService.assert_course_access(
                    db, course_id=effective_course_id, current_user=current_user
                )
            explicit_course = (
                await db.execute(
                    select(Course).where(Course.id == effective_course_id)
                )
            ).scalar_one_or_none()
            if explicit_course is None and course_id is not None:
                raise NotFoundError(
                    "Curso no encontrado.",
                    details={"course_id": str(course_id)},
                )

        try:
            seed = CurriculumSeedSchema.model_validate(job.draft_json)
        except ValidationError as exc:
            errors = _format_validation_errors(exc)
            job.validation_errors = errors
            await db.commit()
            raise BadRequestError(
                "El borrador contiene errores de validación y no puede publicarse.",
                details={"validation_errors": errors},
            ) from exc

        report: SeedLoadReport = await load_curriculum_seed(db, seed)
        profile = (
            await db.execute(
                select(CurriculumProfile).where(
                    CurriculumProfile.code == seed.profile.code
                )
            )
        ).scalar_one_or_none()

        assigned_course_id: uuid.UUID | None = None
        if profile is not None:
            target_course = explicit_course
            if target_course is None:
                meta_course_id = _extract_target_course_id(job.request_meta_json)
                if meta_course_id is not None:
                    target_course = (
                        await db.execute(
                            select(Course).where(Course.id == meta_course_id)
                        )
                    ).scalar_one_or_none()
            if target_course is not None:
                target_course.curriculum_profile_id = profile.id
                assigned_course_id = target_course.id

        now = datetime.now(UTC)
        job.status = CurriculumIngestionStatus.PUBLISHED
        job.published_at = now
        job.validation_errors = []
        job.load_report_json = report.model_dump(mode="json")
        await db.commit()

        return CurriculumIngestionPublishResponse(
            job_id=job.id,
            status=job.status,
            published_at=now,
            load_report=report,
            profile_id=profile.id if profile is not None else None,
            assigned_course_id=assigned_course_id,
        )

    @classmethod
    async def import_seed_json(
        cls,
        db: AsyncSession,
        *,
        raw_json: dict[str, Any],
        dry_run: bool = True,
        course_id: uuid.UUID | None = None,
        current_user: User | None = None,
    ) -> CurriculumJsonImportResponse:
        """Validate and optionally upsert a CurriculumSeedSchema JSON directly."""
        target_course: Course | None = None
        if course_id is not None:
            if current_user is not None:
                await HomeworkCurriculumService.assert_course_access(
                    db, course_id=course_id, current_user=current_user
                )
            target_course = (
                await db.execute(select(Course).where(Course.id == course_id))
            ).scalar_one_or_none()
            if target_course is None:
                raise NotFoundError(
                    "Curso no encontrado.",
                    details={"course_id": str(course_id)},
                )

        try:
            normalized_raw = normalize_seed_dict_seasonal_units(raw_json)
            seed = CurriculumSeedSchema.model_validate(normalized_raw)
        except ValidationError as exc:
            return CurriculumJsonImportResponse(
                valid=False,
                dry_run=dry_run,
                validation_errors=_format_validation_errors(exc),
            )

        diff = await cls.compute_seed_diff(db, seed)
        if dry_run:
            return CurriculumJsonImportResponse(
                valid=True,
                dry_run=True,
                diff_preview=diff,
                load_report=None,
                validation_errors=[],
            )

        report = await load_curriculum_seed(db, seed)
        profile = (
            await db.execute(
                select(CurriculumProfile).where(
                    CurriculumProfile.code == seed.profile.code
                )
            )
        ).scalar_one_or_none()
        assigned_course_id: uuid.UUID | None = None
        if target_course is not None and profile is not None:
            target_course.curriculum_profile_id = profile.id
            assigned_course_id = target_course.id

        await db.commit()
        return CurriculumJsonImportResponse(
            valid=True,
            dry_run=False,
            diff_preview=diff,
            load_report=report,
            validation_errors=[],
            profile_id=profile.id if profile is not None else None,
            assigned_course_id=assigned_course_id,
        )

    @staticmethod
    async def _get_protected_codes_for_profile(
        db: AsyncSession,
        profile: CurriculumProfile,
    ) -> tuple[list[str], list[str]]:
        """Return (protected_item_codes, protected_unit_codes) referenced in history."""
        all_items: list[tuple[CurriculumUnit, CurriculumItem]] = [
            (unit, item) for unit in profile.units for item in unit.items
        ]
        if not all_items:
            return [], []

        item_ids = [item.id for _, item in all_items]
        referenced_ids: set[uuid.UUID] = set()

        for _model_cls, col in (
            (WeeklyLogItem, WeeklyLogItem.curriculum_item_id),
            (HomeworkAttempt, HomeworkAttempt.curriculum_item_id),
            (StudentConceptMastery, StudentConceptMastery.curriculum_item_id),
            (TeacherAlert, TeacherAlert.curriculum_item_id),
        ):
            stmt = select(col).where(col.in_(item_ids)).distinct()
            rows = (await db.execute(stmt)).scalars().all()
            referenced_ids.update(r for r in rows if r is not None)

        protected_item_codes = sorted(
            item.code for _, item in all_items if item.id in referenced_ids
        )
        protected_unit_codes = sorted(
            {
                unit.code
                for unit, item in all_items
                if item.id in referenced_ids
            }
        )
        return protected_item_codes, protected_unit_codes

    @classmethod
    async def get_profile_for_manual_edit(
        cls,
        db: AsyncSession,
        *,
        profile_id: uuid.UUID,
    ) -> CurriculumProfileEditorResponse:
        """Load a published CurriculumProfile as editable CurriculumSeedSchema."""
        stmt = (
            select(CurriculumProfile)
            .where(CurriculumProfile.id == profile_id)
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
        )
        profile = (await db.execute(stmt)).scalar_one_or_none()
        if profile is None:
            raise NotFoundError(
                "Perfil curricular no encontrado.",
                details={"profile_id": str(profile_id)},
            )

        seed_schema = await cls.export_profile_as_seed_schema(
            db, profile_id=profile.id
        )
        protected_items, protected_units = await cls._get_protected_codes_for_profile(
            db, profile
        )
        existing_unit_codes = sorted(u.code for u in profile.units)
        existing_item_codes = sorted(
            item.code for u in profile.units for item in u.items
        )

        return CurriculumProfileEditorResponse(
            profile_id=profile.id,
            seed_json=seed_schema,
            existing_unit_codes=existing_unit_codes,
            existing_item_codes=existing_item_codes,
            protected_unit_codes=protected_units,
            protected_item_codes=protected_items,
            updated_at=profile.updated_at,
        )

    @classmethod
    async def update_published_profile_manually(
        cls,
        db: AsyncSession,
        *,
        profile_id: uuid.UUID,
        raw_json: dict[str, Any],
        delete_removed: bool = True,
    ) -> CurriculumProfileManualUpdateResponse:
        """Manually edit an already-published curriculum profile (units/items/meta).

        - Validates strictly against CurriculumSeedSchema.
        - Upserts metadata, units, and items preserving UUIDs and bumping item versions.
        - Optionally removes omitted units/items ONLY if they have zero historical
          references in weekly logs, attempts, mastery, or alerts.
        """
        stmt = (
            select(CurriculumProfile)
            .where(CurriculumProfile.id == profile_id)
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
            .execution_options(populate_existing=True)
        )
        profile = (await db.execute(stmt)).scalar_one_or_none()
        if profile is None:
            raise NotFoundError(
                "Perfil curricular no encontrado.",
                details={"profile_id": str(profile_id)},
            )

        try:
            seed = CurriculumSeedSchema.model_validate(
                raw_json,
                context={"allow_external_recycle_codes": True},
            )
        except ValidationError as exc:
            errors = _format_validation_errors(exc)
            raise BadRequestError(
                "El currículo contiene errores de validación y no se pudo guardar.",
                error_code="CURRICULUM_VALIDATION_FAILED",
                details={"validation_errors": errors},
            ) from exc

        if seed.profile.code != profile.code:
            raise BadRequestError(
                f"El código del perfil ('{seed.profile.code}') no puede cambiar "
                f"(debe mantenerse '{profile.code}').",
                error_code="PROFILE_CODE_IMMUTABLE",
                details={
                    "expected_code": profile.code,
                    "received_code": seed.profile.code,
                },
            )

        existing_units_by_code = {u.code: u for u in profile.units}
        existing_items_by_code = {
            item.code: item for u in profile.units for item in u.items
        }
        desired_unit_codes = {u.code for u in seed.units}
        desired_item_codes = {i.code for u in seed.units for i in u.items}

        removed_unit_codes = sorted(
            set(existing_units_by_code.keys()) - desired_unit_codes
        )
        removed_item_codes = sorted(
            set(existing_items_by_code.keys()) - desired_item_codes
        )

        protected_items, protected_units = await cls._get_protected_codes_for_profile(
            db, profile
        )
        protected_item_set = set(protected_items)

        deleted_item_codes: list[str] = []
        deleted_unit_codes: list[str] = []

        if delete_removed and (removed_item_codes or removed_unit_codes):
            blocked_items = [
                code for code in removed_item_codes if code in protected_item_set
            ]
            if blocked_items:
                raise ConflictError(
                    message=(
                        "No se pueden eliminar ítems curriculares que ya están "
                        "usados en partes semanales o actividad de alumnos: "
                        f"{', '.join(blocked_items[:8])}. Puedes editar su "
                        "contenido sin eliminarlos."
                    ),
                    error_code="CURRICULUM_ITEM_IN_USE",
                    details={"protected_item_codes": blocked_items},
                )

        # Upsert profile, units, and items first (also handles items moved between units)
        report = await load_curriculum_seed(db, seed)

        if delete_removed:
            for item_code in removed_item_codes:
                item_obj = existing_items_by_code.get(item_code)
                if item_obj is not None:
                    await db.delete(item_obj)
                    deleted_item_codes.append(item_code)
            if deleted_item_codes:
                await db.flush()

            for unit_code in removed_unit_codes:
                unit_obj = existing_units_by_code.get(unit_code)
                if unit_obj is not None:
                    await db.delete(unit_obj)
                    deleted_unit_codes.append(unit_code)
            if deleted_unit_codes:
                await db.flush()

        await db.commit()

        # Reload cleanly to return canonical seed and updated protection lists
        reloaded = (
            await db.execute(
                select(CurriculumProfile)
                .where(CurriculumProfile.id == profile_id)
                .options(
                    selectinload(CurriculumProfile.units).selectinload(
                        CurriculumUnit.items
                    )
                )
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        updated_seed = await cls.export_profile_as_seed_schema(
            db, profile_id=reloaded.id
        )
        (
            remaining_protected_items,
            remaining_protected_units,
        ) = await cls._get_protected_codes_for_profile(db, reloaded)

        return CurriculumProfileManualUpdateResponse(
            profile_id=reloaded.id,
            load_report=report,
            deleted_unit_codes=deleted_unit_codes,
            deleted_item_codes=deleted_item_codes,
            protected_unit_codes=remaining_protected_units,
            protected_item_codes=remaining_protected_items,
            seed_json=updated_seed,
            updated_at=reloaded.updated_at,
        )


def parse_doc_roles_json(
    raw_doc_roles: str | None,
    filenames: list[str],
) -> list[CurriculumDocumentRole]:
    """Parse optional JSON array or dict mapping filenames to CurriculumDocumentRole."""
    if not raw_doc_roles or not raw_doc_roles.strip():
        return [classify_document_role(name) for name in filenames]

    try:
        parsed = json.loads(raw_doc_roles)
    except json.JSONDecodeError as exc:
        raise BadRequestError(
            "El campo 'doc_roles' debe ser JSON válido (lista o diccionario)."
        ) from exc

    roles: list[CurriculumDocumentRole] = []
    if isinstance(parsed, list):
        for idx, name in enumerate(filenames):
            candidate = str(parsed[idx]).strip().lower() if idx < len(parsed) else ""
            if candidate in _VALID_DOC_ROLES:
                roles.append(candidate)  # type: ignore[arg-type]
            else:
                roles.append(classify_document_role(name))
        return roles

    if isinstance(parsed, dict):
        for name in filenames:
            candidate = str(parsed.get(name, "")).strip().lower()
            if candidate in _VALID_DOC_ROLES:
                roles.append(candidate)  # type: ignore[arg-type]
            else:
                roles.append(classify_document_role(name))
        return roles

    raise BadRequestError("El campo 'doc_roles' debe ser una lista o un objeto JSON.")
