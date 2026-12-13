import uuid
from datetime import UTC, date, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.core.logging import logger
from app.homework.models import CurriculumProfile, WeeklyClassLog, WeeklyLogStatus
from app.homework.repositories import (
    CourseHomeworkRepository,
    CurriculumRepository,
    WeeklyClassLogRepository,
)
from app.homework.schemas import (
    CourseRosterResponse,
    CourseRosterStudentSchema,
    CurriculumItemTreeSchema,
    CurriculumProfileTreeSchema,
    CurriculumUnitTreeSchema,
    ItemCoveredWeekSchema,
    WeeklyClassLogCreateRequest,
    WeeklyClassLogPublishResponse,
    WeeklyClassLogUpdateRequest,
)
from app.models.academic import Course, CourseEnrollment, LearningBand, User, UserRole


def on_weekly_log_published(
    *,
    weekly_log_id: uuid.UUID,
    course_id: uuid.UUID,
    item_count: int,
) -> bool:
    """Dispatch Celery ``generate_initial_weekly_packs`` upon weekly log publish.

    Logs only non-PII identifiers (UUIDs and item count). Gracefully returns False
    if the Celery/Redis broker is unreachable so publishing never fails with 500.
    """
    from app.homework.tasks import generate_initial_weekly_packs

    try:
        generate_initial_weekly_packs.delay(str(weekly_log_id))
    except Exception as exc:
        logger.warning(
            "WeeklyClassLog published but Celery dispatch failed",
            extra={
                "weekly_log_id": str(weekly_log_id),
                "course_id": str(course_id),
                "item_count": item_count,
                "error_type": type(exc).__name__,
            },
        )
        return False

    logger.info(
        "Dispatched Celery generate_initial_weekly_packs for published WeeklyClassLog",
        extra={
            "weekly_log_id": str(weekly_log_id),
            "course_id": str(course_id),
            "item_count": item_count,
        },
    )
    return True


def _deduplicate_ids(item_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Return unique UUIDs preserving input order."""
    return list(dict.fromkeys(item_ids))


class HomeworkCurriculumService:
    """Service layer orchestrating curriculum lookup, private bands, and weekly logs."""

    @staticmethod
    async def assert_course_access(
        db: AsyncSession,
        course_id: uuid.UUID,
        current_user: User,
    ) -> Course:
        """Verify course exists and current_user is ADMIN or an assigned TEACHER."""
        course = await CourseHomeworkRepository.get_course_by_id(db, course_id)
        if course is None:
            raise NotFoundError(
                message=f"Curso con ID '{course_id}' no encontrado.",
                details={"course_id": str(course_id)},
            )

        if current_user.role in (UserRole.SUPERADMIN, UserRole.ADMIN):
            return course

        if current_user.role == UserRole.TEACHER:
            assigned = await CourseHomeworkRepository.is_teacher_assigned(
                db, course_id=course.id, teacher_id=current_user.id
            )
            if assigned:
                return course

        raise AuthorizationError(
            message="No tienes permiso para gestionar este curso.",
            details={"course_id": str(course_id)},
        )

    @staticmethod
    async def _validate_curriculum_items(
        db: AsyncSession,
        item_ids: list[uuid.UUID],
        course: Course,
    ) -> list[uuid.UUID]:
        """Deduplicate and verify curriculum items exist and match course profile."""
        unique_ids = _deduplicate_ids(item_ids)
        if not unique_ids:
            return []

        items = await CurriculumRepository.get_items_by_ids(db, unique_ids)
        found_by_id = {item.id: item for item in items}
        missing_ids = [
            str(item_id) for item_id in unique_ids if item_id not in found_by_id
        ]
        if missing_ids:
            raise NotFoundError(
                message="Uno o más ítems curriculares no existen.",
                details={"missing_item_ids": missing_ids},
            )

        if course.curriculum_profile_id is not None:
            mismatched_ids = [
                str(item.id)
                for item in items
                if item.unit.profile_id != course.curriculum_profile_id
            ]
            if mismatched_ids:
                raise BadRequestError(
                    message=(
                        "Algunos ítems curriculares no pertenecen al perfil "
                        "asignado a este curso."
                    ),
                    error_code="CURRICULUM_PROFILE_MISMATCH",
                    details={"mismatched_item_ids": mismatched_ids},
                )

        return unique_ids

    @staticmethod
    async def list_profiles(db: AsyncSession) -> list[CurriculumProfile]:
        """Return all available multi-level curriculum profiles."""
        return await CurriculumRepository.list_profiles(db)

    @staticmethod
    async def get_profile_tree(
        db: AsyncSession, profile_id: uuid.UUID
    ) -> CurriculumProfile | None:
        """Return a curriculum profile with its ordered units and items."""
        return await CurriculumRepository.get_profile_by_id(db, profile_id)

    @staticmethod
    async def get_profile_tree_response(
        db: AsyncSession,
        profile_id: uuid.UUID,
        current_user: User,
        course_id: uuid.UUID | None = None,
    ) -> CurriculumProfileTreeSchema:
        """Build ordered curriculum tree with optional course week coverage."""
        coverage_by_item: dict[uuid.UUID, list[ItemCoveredWeekSchema]] = {}
        if course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=course_id, current_user=current_user
            )
            raw_coverage = await WeeklyClassLogRepository.get_item_coverage_for_course(
                db, course_id=course_id
            )
            coverage_by_item = {
                item_id: [
                    ItemCoveredWeekSchema(
                        weekly_log_id=log_id,
                        week_start_date=week_date,
                        status=log_status,
                    )
                    for log_id, week_date, log_status in entries
                ]
                for item_id, entries in raw_coverage.items()
            }

        profile = await CurriculumRepository.get_profile_by_id(db, profile_id)
        if profile is None:
            raise NotFoundError(
                message=f"Perfil curricular con ID '{profile_id}' no encontrado.",
                details={"profile_id": str(profile_id)},
            )

        ordered_units = sorted(profile.units, key=lambda u: (u.term, u.sort_order))
        unit_schemas: list[CurriculumUnitTreeSchema] = []
        for unit in ordered_units:
            ordered_items = sorted(unit.items, key=lambda i: i.sort_order)
            item_schemas = [
                CurriculumItemTreeSchema(
                    id=item.id,
                    unit_id=item.unit_id,
                    code=item.code,
                    title=item.title,
                    item_type=item.item_type,
                    target_content=item.target_content,
                    common_traps=item.common_traps,
                    scaffolding_rules=item.scaffolding_rules,
                    few_shot_examples=item.few_shot_examples,
                    recycles_item_codes=item.recycles_item_codes,
                    sort_order=item.sort_order,
                    version=item.version,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                    covered_weeks=coverage_by_item.get(item.id, []),
                )
                for item in ordered_items
            ]
            unit_schemas.append(
                CurriculumUnitTreeSchema(
                    id=unit.id,
                    profile_id=unit.profile_id,
                    code=unit.code,
                    title=unit.title,
                    unit_type=unit.unit_type,
                    term=unit.term,
                    sort_order=unit.sort_order,
                    paired_unit_code=unit.paired_unit_code,
                    items=item_schemas,
                    created_at=unit.created_at,
                    updated_at=unit.updated_at,
                )
            )

        return CurriculumProfileTreeSchema(
            id=profile.id,
            code=profile.code,
            name=profile.name,
            age_min=profile.age_min,
            age_max=profile.age_max,
            cefr_level=profile.cefr_level,
            session_minutes_target=profile.session_minutes_target,
            exercises_per_daily_pack=profile.exercises_per_daily_pack,
            exercises_per_friday_quiz=profile.exercises_per_friday_quiz,
            allowed_archetypes=profile.allowed_archetypes,
            band_defaults=profile.band_defaults,
            tone_guidelines=profile.tone_guidelines,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
            units=unit_schemas,
        )

    @staticmethod
    async def get_course_roster(
        db: AsyncSession,
        course_id: uuid.UUID,
        current_user: User,
    ) -> CourseRosterResponse:
        """Return course roster with private learning_band for ADMIN/TEACHER."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        rows = await CourseHomeworkRepository.list_course_roster(db, course.id)
        students = [
            CourseRosterStudentSchema(
                enrollment_id=enrollment.id,
                course_id=enrollment.course_id,
                student_id=student.id,
                first_name=student.first_name,
                full_name=student.full_name,
                status=enrollment.status,
                learning_band=enrollment.learning_band,
                updated_at=enrollment.updated_at,
            )
            for enrollment, student in rows
        ]
        return CourseRosterResponse(
            course_id=course.id,
            course_code=course.code,
            course_name=course.name,
            curriculum_profile_id=course.curriculum_profile_id,
            students=students,
        )

    @staticmethod
    async def update_student_learning_band(
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        student_id: uuid.UUID,
        learning_band: LearningBand,
        current_user: User,
    ) -> CourseEnrollment:
        """Update a student's private learning_band within an authorized course."""
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        enrollment = await CourseHomeworkRepository.get_enrollment(
            db, course_id=course_id, student_id=student_id
        )
        if enrollment is None:
            raise NotFoundError(
                message="Matrícula no encontrada para este alumno en el curso.",
                details={
                    "course_id": str(course_id),
                    "student_id": str(student_id),
                },
            )

        enrollment.learning_band = learning_band
        await db.commit()
        await db.refresh(enrollment)
        return enrollment

    @staticmethod
    async def create_weekly_log(
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        teacher_id: uuid.UUID,
        week_start_date: date,
        curriculum_item_ids: list[uuid.UUID],
        teacher_notes: str | None = None,
    ) -> WeeklyClassLog:
        """Create and commit a draft weekly class log for a course."""
        log = await WeeklyClassLogRepository.create_log(
            db,
            course_id=course_id,
            teacher_id=teacher_id,
            week_start_date=week_start_date,
            curriculum_item_ids=curriculum_item_ids,
            teacher_notes=teacher_notes,
        )
        await db.commit()
        await db.refresh(log, attribute_names=["log_items"])
        return log

    @staticmethod
    async def create_weekly_log_for_user(
        db: AsyncSession,
        payload: WeeklyClassLogCreateRequest,
        current_user: User,
    ) -> WeeklyClassLog:
        """Validate ownership, uniqueness, and items, then create a draft log."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=payload.course_id, current_user=current_user
        )

        existing = await WeeklyClassLogRepository.get_by_course_and_week(
            db,
            course_id=course.id,
            week_start_date=payload.week_start_date,
        )
        if existing is not None:
            raise ConflictError(
                message=(
                    "Ya existe un parte semanal para este curso en la semana indicada."
                ),
                error_code="WEEKLY_LOG_ALREADY_EXISTS",
                details={
                    "course_id": str(course.id),
                    "week_start_date": payload.week_start_date.isoformat(),
                },
            )

        unique_item_ids = await HomeworkCurriculumService._validate_curriculum_items(
            db, payload.curriculum_item_ids, course
        )

        try:
            log = await WeeklyClassLogRepository.create_log(
                db,
                course_id=course.id,
                teacher_id=current_user.id,
                week_start_date=payload.week_start_date,
                curriculum_item_ids=unique_item_ids,
                teacher_notes=payload.teacher_notes,
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise ConflictError(
                message=(
                    "Ya existe un parte semanal para este curso en la semana indicada."
                ),
                error_code="WEEKLY_LOG_ALREADY_EXISTS",
                details={
                    "course_id": str(course.id),
                    "week_start_date": payload.week_start_date.isoformat(),
                },
            ) from exc

        await db.refresh(log, attribute_names=["log_items"])
        return log

    @staticmethod
    async def list_weekly_logs(
        db: AsyncSession,
        course_id: uuid.UUID,
        current_user: User,
    ) -> list[WeeklyClassLog]:
        """List weekly logs for an authorized course ordered newest first."""
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        return await WeeklyClassLogRepository.list_by_course(db, course_id=course_id)

    @staticmethod
    async def get_weekly_log(
        db: AsyncSession,
        log_id: uuid.UUID,
        current_user: User,
    ) -> WeeklyClassLog:
        """Fetch a single weekly log after verifying existence and course ownership."""
        log = await WeeklyClassLogRepository.get_by_id(db, log_id=log_id)
        if log is None:
            raise NotFoundError(
                message=f"Parte semanal con ID '{log_id}' no encontrado.",
                details={"log_id": str(log_id)},
            )
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=log.course_id, current_user=current_user
        )
        return log

    @staticmethod
    async def update_weekly_log(
        db: AsyncSession,
        log_id: uuid.UUID,
        payload: WeeklyClassLogUpdateRequest,
        current_user: User,
    ) -> WeeklyClassLog:
        """Apply draft or controlled published updates to a WeeklyClassLog."""
        log = await WeeklyClassLogRepository.get_by_id(db, log_id=log_id)
        if log is None:
            raise NotFoundError(
                message=f"Parte semanal con ID '{log_id}' no encontrado.",
                details={"log_id": str(log_id)},
            )
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=log.course_id, current_user=current_user
        )

        fields_set = payload.model_fields_set
        if (
            "curriculum_item_ids" in fields_set
            and payload.curriculum_item_ids is not None
        ):
            unique_item_ids = (
                await HomeworkCurriculumService._validate_curriculum_items(
                    db, payload.curriculum_item_ids, course
                )
            )
            if log.status == WeeklyLogStatus.PUBLISHED and len(unique_item_ids) == 0:
                raise ConflictError(
                    message=(
                        "Un parte semanal publicado debe conservar al menos "
                        "un ítem curricular."
                    ),
                    error_code="PUBLISHED_LOG_REQUIRES_ITEMS",
                    details={"log_id": str(log.id)},
                )
            await WeeklyClassLogRepository.replace_log_items(db, log, unique_item_ids)

        if "teacher_notes" in fields_set:
            log.teacher_notes = payload.teacher_notes

        await db.commit()
        await db.refresh(log, attribute_names=["log_items"])
        return log

    @staticmethod
    async def publish_weekly_log(
        db: AsyncSession,
        log_id: uuid.UUID,
        current_user: User,
    ) -> WeeklyClassLogPublishResponse:
        """Validate >= 1 item, publish a draft log, and trigger the Celery hook."""
        log = await WeeklyClassLogRepository.get_by_id(db, log_id=log_id)
        if log is None:
            raise NotFoundError(
                message=f"Parte semanal con ID '{log_id}' no encontrado.",
                details={"log_id": str(log_id)},
            )
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=log.course_id, current_user=current_user
        )

        if log.status == WeeklyLogStatus.PUBLISHED:
            raise ConflictError(
                message="El parte semanal ya se encuentra publicado.",
                error_code="WEEKLY_LOG_ALREADY_PUBLISHED",
                details={"log_id": str(log.id)},
            )

        item_count = len(log.curriculum_item_ids)
        if item_count < 1:
            raise ConflictError(
                message=(
                    "Debe seleccionar al menos un ítem curricular antes de "
                    "publicar el parte semanal."
                ),
                error_code="WEEKLY_LOG_EMPTY_ITEMS",
                details={"log_id": str(log.id)},
            )

        log.status = WeeklyLogStatus.PUBLISHED
        log.published_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(log, attribute_names=["log_items"])

        hook_dispatched = on_weekly_log_published(
            weekly_log_id=log.id,
            course_id=log.course_id,
            item_count=item_count,
        )

        return WeeklyClassLogPublishResponse(
            id=log.id,
            course_id=log.course_id,
            teacher_id=log.teacher_id,
            week_start_date=log.week_start_date,
            curriculum_item_ids=log.curriculum_item_ids,
            teacher_notes=log.teacher_notes,
            status=log.status,
            published_at=log.published_at,
            created_at=log.created_at,
            updated_at=log.updated_at,
            generation_hook_dispatched=hook_dispatched,
        )
