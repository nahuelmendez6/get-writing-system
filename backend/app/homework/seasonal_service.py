"""Seasonal homework plans (Christmas, Easter, Summer Review) for active & pre-enrolled students."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestError, NotFoundError
from app.homework.ai_client import (
    HomeworkAIClientProtocol,
    HomeworkAIServiceClient,
    HomeworkAIServiceError,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    SeasonalHomeworkPlan,
    SeasonalPeriodType,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    build_generation_request,
)
from app.homework.reinforcement_service import (
    _build_local_fallback_reinforcement_output,
)
from app.homework.repositories import CurriculumRepository
from app.homework.seasonal_taxonomy import SEASON_TAG_REGEX, normalize_season_slug
from app.homework.services import HomeworkCurriculumService
from app.homework.srs_service import SRSSelectorService
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    LearningBand,
    User,
)


class SeasonalPlanUpsertRequest(BaseModel):
    """Create or update a published festivity (Halloween/Christmas/Easter/dynamic) or Summer Review plan."""

    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID | None = None
    curriculum_profile_id: uuid.UUID
    period_type: str = Field(
        ...,
        min_length=2,
        max_length=40,
        pattern=SEASON_TAG_REGEX,
    )
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    curriculum_item_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=60)
    total_sessions: int = Field(default=5, ge=1, le=30)
    is_published: bool = True
    open_for_pre_enrolled: bool = True
    available_from: date | None = None
    available_until: date | None = None

    @field_validator("period_type", mode="before")
    @classmethod
    def _normalize_period_type(cls, value: object) -> str:
        raw = value.value if isinstance(value, SeasonalPeriodType) else str(value or "")
        normalized = normalize_season_slug(raw)
        if not normalized:
            raise ValueError(
                "El tipo de periodo estacional (period_type) debe ser un identificador válido."
            )
        return normalized

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El título del plan estacional no puede estar vacío.")
        return cleaned


class SeasonalPlanSchema(BaseModel):
    """Serialized seasonal homework plan (any festivity slug or summer)."""

    id: uuid.UUID
    course_id: uuid.UUID | None = None
    curriculum_profile_id: uuid.UUID
    period_type: str
    title: str
    description: str
    curriculum_item_ids: list[uuid.UUID]
    total_sessions: int
    is_published: bool
    open_for_pre_enrolled: bool
    available_from: date | None = None
    available_until: date | None = None
    created_at: datetime
    updated_at: datetime


def _serialize_plan(plan: SeasonalHomeworkPlan) -> SeasonalPlanSchema:
    return SeasonalPlanSchema(
        id=plan.id,
        course_id=plan.course_id,
        curriculum_profile_id=plan.curriculum_profile_id,
        period_type=plan.period_type,
        title=plan.title,
        description=plan.description,
        curriculum_item_ids=[uuid.UUID(x) for x in (plan.curriculum_item_ids_json or [])],
        total_sessions=plan.total_sessions,
        is_published=plan.is_published,
        open_for_pre_enrolled=plan.open_for_pre_enrolled,
        available_from=plan.available_from,
        available_until=plan.available_until,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


class SeasonalHomeworkService:
    """Manages Christmas, Easter, and Summer Review plans and student pack generation."""

    @classmethod
    async def upsert_plan(
        cls,
        db: AsyncSession,
        *,
        payload: SeasonalPlanUpsertRequest,
        current_user: User,
    ) -> SeasonalPlanSchema:
        """Create or update a seasonal homework plan for a course or curriculum profile."""
        if payload.course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=payload.course_id, current_user=current_user
            )

        profile = (
            await db.execute(
                select(CurriculumProfile).where(
                    CurriculumProfile.id == payload.curriculum_profile_id
                )
            )
        ).scalar_one_or_none()
        if profile is None:
            raise NotFoundError(
                message="Perfil curricular no encontrado.",
                details={"curriculum_profile_id": str(payload.curriculum_profile_id)},
            )

        unique_ids = list(dict.fromkeys(payload.curriculum_item_ids))
        items = await CurriculumRepository.get_items_by_ids(db, unique_ids)
        if len(items) != len(unique_ids):
            raise BadRequestError(
                message="Uno o más contenidos curriculares seleccionados no existen."
            )

        stmt = select(SeasonalHomeworkPlan).where(
            SeasonalHomeworkPlan.curriculum_profile_id == payload.curriculum_profile_id,
            SeasonalHomeworkPlan.period_type == payload.period_type,
        )
        if payload.course_id is not None:
            stmt = stmt.where(SeasonalHomeworkPlan.course_id == payload.course_id)
        else:
            stmt = stmt.where(SeasonalHomeworkPlan.course_id.is_(None))

        existing = (await db.execute(stmt)).scalar_one_or_none()
        item_strs = [str(uid) for uid in unique_ids]

        if existing is None:
            plan = SeasonalHomeworkPlan(
                course_id=payload.course_id,
                curriculum_profile_id=payload.curriculum_profile_id,
                period_type=payload.period_type,
                title=payload.title,
                description=payload.description.strip(),
                curriculum_item_ids_json=item_strs,
                total_sessions=payload.total_sessions,
                is_published=payload.is_published,
                open_for_pre_enrolled=payload.open_for_pre_enrolled,
                available_from=payload.available_from,
                available_until=payload.available_until,
                created_by=current_user.id,
            )
            db.add(plan)
        else:
            plan = existing
            plan.title = payload.title
            plan.description = payload.description.strip()
            plan.curriculum_item_ids_json = item_strs
            plan.total_sessions = payload.total_sessions
            plan.is_published = payload.is_published
            plan.open_for_pre_enrolled = payload.open_for_pre_enrolled
            plan.available_from = payload.available_from
            plan.available_until = payload.available_until

        await db.commit()
        await db.refresh(plan)
        return _serialize_plan(plan)

    @classmethod
    async def list_plans(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        course_id: uuid.UUID | None = None,
        curriculum_profile_id: uuid.UUID | None = None,
        period_type: str | None = None,
    ) -> list[SeasonalPlanSchema]:
        """List seasonal plans visible to ADMIN/TEACHER."""
        if course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=course_id, current_user=current_user
            )

        stmt = select(SeasonalHomeworkPlan).order_by(
            SeasonalHomeworkPlan.updated_at.desc()
        )
        if course_id is not None:
            stmt = stmt.where(
                or_(
                    SeasonalHomeworkPlan.course_id == course_id,
                    SeasonalHomeworkPlan.course_id.is_(None),
                )
            )
        if curriculum_profile_id is not None:
            stmt = stmt.where(
                SeasonalHomeworkPlan.curriculum_profile_id == curriculum_profile_id
            )
        if period_type is not None:
            normalized_period = normalize_season_slug(
                period_type.value
                if isinstance(period_type, SeasonalPeriodType)
                else period_type
            )
            if normalized_period:
                stmt = stmt.where(
                    SeasonalHomeworkPlan.period_type == normalized_period
                )

        rows = list((await db.execute(stmt)).scalars().all())
        return [_serialize_plan(r) for r in rows]

    @classmethod
    async def ensure_seasonal_packs_for_student(
        cls,
        db: AsyncSession,
        *,
        student: User,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> list[HomeworkPack]:
        """Resolve or generate active festivity & summer packs for an enrolled/pre-enrolled student."""
        enr_stmt = (
            select(CourseEnrollment)
            .where(
                CourseEnrollment.student_id == student.id,
                CourseEnrollment.status.in_(
                    (
                        EnrollmentStatus.ACTIVE,
                        EnrollmentStatus.PRE_ENROLLED,
                        EnrollmentStatus.COMPLETED,
                    )
                ),
            )
            .options(
                selectinload(CourseEnrollment.course).selectinload(
                    Course.curriculum_profile
                ),
                selectinload(CourseEnrollment.summer_profile),
            )
        )
        enrollments = list((await db.execute(enr_stmt)).scalars().all())
        if not enrollments:
            return []

        course_ids = [e.course_id for e in enrollments]
        summer_profile_ids: set[uuid.UUID] = set()
        band_by_course: dict[uuid.UUID, LearningBand] = {}
        course_by_id: dict[uuid.UUID, Course] = {}
        is_only_pre_enrolled = all(
            e.status == EnrollmentStatus.PRE_ENROLLED for e in enrollments
        )

        for enr in enrollments:
            band_by_course[enr.course_id] = enr.learning_band
            if enr.course is not None:
                course_by_id[enr.course_id] = enr.course
            if enr.summer_profile_id is not None:
                summer_profile_ids.add(enr.summer_profile_id)
            elif enr.course is not None and enr.course.curriculum_profile_id is not None:
                summer_profile_ids.add(enr.course.curriculum_profile_id)

        plan_filters = [SeasonalHomeworkPlan.course_id.in_(course_ids)]
        if summer_profile_ids:
            plan_filters.append(
                (SeasonalHomeworkPlan.period_type == SeasonalPeriodType.SUMMER.value)
                & (SeasonalHomeworkPlan.curriculum_profile_id.in_(summer_profile_ids))
            )

        plans_stmt = (
            select(SeasonalHomeworkPlan)
            .where(
                SeasonalHomeworkPlan.is_published.is_(True),
                or_(*plan_filters),
            )
            .options(selectinload(SeasonalHomeworkPlan.curriculum_profile))
            .order_by(SeasonalHomeworkPlan.updated_at.desc())
        )
        plans = list((await db.execute(plans_stmt)).scalars().all())
        if not plans:
            return []

        today = datetime.now(UTC).date()
        result_packs: list[HomeworkPack] = []

        for plan in plans:
            if is_only_pre_enrolled and not plan.open_for_pre_enrolled:
                continue
            if plan.available_from and today < plan.available_from:
                continue
            if plan.available_until and today > plan.available_until:
                continue

            existing_pack = (
                await db.execute(
                    select(HomeworkPack)
                    .where(
                        HomeworkPack.student_id == student.id,
                        HomeworkPack.seasonal_plan_id == plan.id,
                    )
                    .options(
                        selectinload(HomeworkPack.course).selectinload(
                            Course.curriculum_profile
                        )
                    )
                    .order_by(HomeworkPack.day_index.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()

            if existing_pack is not None:
                result_packs.append(existing_pack)
                continue

            item_ids = [uuid.UUID(x) for x in (plan.curriculum_item_ids_json or [])]
            items = await CurriculumRepository.get_items_by_ids(db, item_ids)
            if not items:
                continue

            target_course_id = plan.course_id or enrollments[0].course_id
            band = band_by_course.get(target_course_id, LearningBand.CORE)
            profile = plan.curriculum_profile
            is_summer = plan.period_type == SeasonalPeriodType.SUMMER.value
            pack_kind = (
                HomeworkPackKind.SUMMER_REVIEW
                if is_summer
                else HomeworkPackKind.FESTIVITY
            )
            pack_type_lit = "summer_review" if is_summer else "festivity"

            # Existing students in Summer also recycle weakest SRS items; new pre-enrolled students gracefully get []
            srs_items: list[CurriculumItem] = []
            if is_summer and not is_only_pre_enrolled:
                srs_items = await SRSSelectorService.get_review_items(
                    db,
                    student_id=student.id,
                    weekly_item_ids=[it.id for it in items],
                    limit=3,
                )

            gen_request = build_generation_request(
                profile=profile,
                weekly_items=items[:8],
                srs_review_items=srs_items,
                difficulty_band=band,
                pack_type=pack_type_lit,  # type: ignore[arg-type]
                teacher_notes=plan.description or plan.title,
            )

            client: HomeworkAIClientProtocol = ai_client or HomeworkAIServiceClient()
            try:
                output = await client.generate_pack(gen_request)
                await HomeworkPackGenerationService._record_be14_usage(
                    db,
                    output=output,
                    weekly_log_id=plan.id,
                    band=band,
                    day_index=1,
                    pack_type=pack_type_lit,  # type: ignore[arg-type]
                )
            except HomeworkAIServiceError:
                output = _build_local_fallback_reinforcement_output(
                    items=items[:8],
                    profile=profile,
                    band=band,
                    exercise_count=min(6, profile.exercises_per_daily_pack),
                )

            pack = HomeworkPack(
                student_id=student.id,
                weekly_log_id=None,
                course_id=target_course_id,
                seasonal_plan_id=plan.id,
                assignment_source=(
                    "summer_plan" if is_summer else "festivity"
                ),
                teacher_note=plan.description or None,
                pack_type=pack_kind,
                day_index=1,
                target_date=today,
                band_snapshot=band,
                pack_title=plan.title,
                estimated_minutes=output.estimated_minutes,
                exercises_json=[
                    ex.model_dump(mode="json") for ex in output.exercises
                ],
                prompt_version=output.prompt_version,
                model_used=output.model_used,
                token_usage_json=output.token_usage.model_dump(mode="json"),
                status=HomeworkPackStatus.READY,
            )
            pack.course = course_by_id.get(target_course_id)
            db.add(pack)
            await db.flush()
            result_packs.append(pack)

        if result_packs:
            await db.commit()
        return result_packs
