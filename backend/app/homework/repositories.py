import uuid
from collections import defaultdict
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    StudentConceptMastery,
    StudentGamificationStats,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
)


class CurriculumRepository:
    """Data access layer for multi-level curriculum profiles, units, and items."""

    @staticmethod
    async def list_profiles(db: AsyncSession) -> list[CurriculumProfile]:
        """Return all curriculum profiles ordered by code."""
        stmt = select(CurriculumProfile).order_by(CurriculumProfile.code)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_profile_by_code(
        db: AsyncSession, code: str
    ) -> CurriculumProfile | None:
        """Fetch a curriculum profile with its full unit/item tree by code."""
        stmt = (
            select(CurriculumProfile)
            .where(CurriculumProfile.code == code)
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_profile_by_id(
        db: AsyncSession, profile_id: uuid.UUID
    ) -> CurriculumProfile | None:
        """Fetch a curriculum profile with its full unit/item tree by UUID."""
        stmt = (
            select(CurriculumProfile)
            .where(CurriculumProfile.id == profile_id)
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_item_by_code(db: AsyncSession, code: str) -> CurriculumItem | None:
        """Fetch a single curriculum item by its unique code."""
        stmt = select(CurriculumItem).where(CurriculumItem.code == code)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_items_by_ids(
        db: AsyncSession, item_ids: list[uuid.UUID]
    ) -> list[CurriculumItem]:
        """Fetch curriculum items by UUIDs with their parent unit eagerly loaded."""
        if not item_ids:
            return []
        stmt = (
            select(CurriculumItem)
            .where(CurriculumItem.id.in_(item_ids))
            .options(selectinload(CurriculumItem.unit))
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_items_by_codes(
        db: AsyncSession, codes: list[str]
    ) -> list[CurriculumItem]:
        """Fetch curriculum items by unique code strings."""
        if not codes:
            return []
        stmt = select(CurriculumItem).where(CurriculumItem.code.in_(codes))
        result = await db.execute(stmt)
        return list(result.scalars().all())


class CourseHomeworkRepository:
    """Data access layer for courses, teacher assignments, and private enrollments."""

    @staticmethod
    async def get_course_by_id(db: AsyncSession, course_id: uuid.UUID) -> Course | None:
        """Fetch a course by UUID."""
        stmt = select(Course).where(Course.id == course_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def is_teacher_assigned(
        db: AsyncSession, course_id: uuid.UUID, teacher_id: uuid.UUID
    ) -> bool:
        """Check whether a teacher is explicitly assigned to a course."""
        stmt = select(CourseTeacher.id).where(
            CourseTeacher.course_id == course_id,
            CourseTeacher.teacher_id == teacher_id,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def list_course_roster(
        db: AsyncSession, course_id: uuid.UUID
    ) -> list[tuple[CourseEnrollment, User]]:
        """List enrollments and student accounts for a course ordered by full name."""
        stmt = (
            select(CourseEnrollment, User)
            .join(User, CourseEnrollment.student_id == User.id)
            .where(CourseEnrollment.course_id == course_id)
            .order_by(User.full_name.asc(), User.id.asc())
        )
        result = await db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    @staticmethod
    async def list_active_enrollments(
        db: AsyncSession, course_id: uuid.UUID
    ) -> list[tuple[CourseEnrollment, User]]:
        """List active student enrollments with active User accounts for a course."""
        stmt = (
            select(CourseEnrollment, User)
            .join(User, CourseEnrollment.student_id == User.id)
            .where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.status == EnrollmentStatus.ACTIVE,
                User.is_active.is_(True),
            )
            .order_by(CourseEnrollment.created_at.asc(), User.id.asc())
        )
        result = await db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    @staticmethod
    async def get_enrollment(
        db: AsyncSession, course_id: uuid.UUID, student_id: uuid.UUID
    ) -> CourseEnrollment | None:
        """Fetch a specific student's enrollment in a course."""
        stmt = select(CourseEnrollment).where(
            CourseEnrollment.course_id == course_id,
            CourseEnrollment.student_id == student_id,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()


class WeeklyClassLogRepository:
    """Data access layer for teacher WeeklyClassLog entries and linked items."""

    @staticmethod
    async def get_by_id(db: AsyncSession, log_id: uuid.UUID) -> WeeklyClassLog | None:
        """Fetch a WeeklyClassLog by UUID with its linked curriculum items."""
        stmt = (
            select(WeeklyClassLog)
            .where(WeeklyClassLog.id == log_id)
            .options(selectinload(WeeklyClassLog.log_items))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_course_and_week(
        db: AsyncSession,
        course_id: uuid.UUID,
        week_start_date: date,
    ) -> WeeklyClassLog | None:
        """Fetch a weekly log for a specific course and Monday week_start_date."""
        stmt = (
            select(WeeklyClassLog)
            .where(
                WeeklyClassLog.course_id == course_id,
                WeeklyClassLog.week_start_date == week_start_date,
            )
            .options(selectinload(WeeklyClassLog.log_items))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_by_course(
        db: AsyncSession, course_id: uuid.UUID
    ) -> list[WeeklyClassLog]:
        """List all weekly class logs for a course ordered newest first."""
        stmt = (
            select(WeeklyClassLog)
            .where(WeeklyClassLog.course_id == course_id)
            .options(selectinload(WeeklyClassLog.log_items))
            .order_by(WeeklyClassLog.week_start_date.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_item_coverage_for_course(
        db: AsyncSession, course_id: uuid.UUID
    ) -> dict[uuid.UUID, list[tuple[uuid.UUID, date, WeeklyLogStatus]]]:
        """Return mapping of curriculum_item_id to chronologically ordered log weeks."""
        stmt = (
            select(
                WeeklyLogItem.curriculum_item_id,
                WeeklyClassLog.id,
                WeeklyClassLog.week_start_date,
                WeeklyClassLog.status,
            )
            .join(WeeklyClassLog, WeeklyLogItem.weekly_log_id == WeeklyClassLog.id)
            .where(WeeklyClassLog.course_id == course_id)
            .order_by(WeeklyClassLog.week_start_date.asc())
        )
        result = await db.execute(stmt)
        coverage: dict[uuid.UUID, list[tuple[uuid.UUID, date, WeeklyLogStatus]]] = (
            defaultdict(list)
        )
        seen_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()
        for item_id, log_id, week_date, log_status in result.all():
            pair = (item_id, log_id)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            coverage[item_id].append((log_id, week_date, log_status))
        return dict(coverage)

    @staticmethod
    async def create_log(
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        teacher_id: uuid.UUID,
        week_start_date: date,
        curriculum_item_ids: list[uuid.UUID],
        teacher_notes: str | None = None,
        day_items: dict[int, list[uuid.UUID]] | None = None,
        day_notes_json: dict[str, str] | None = None,
    ) -> WeeklyClassLog:
        """Create a draft WeeklyClassLog and link selected week/day curriculum items."""
        log = WeeklyClassLog(
            course_id=course_id,
            teacher_id=teacher_id,
            week_start_date=week_start_date,
            teacher_notes=teacher_notes,
            published_days_json=[],
            day_notes_json=dict(day_notes_json or {}),
        )
        db.add(log)
        await db.flush()

        for item_id in curriculum_item_ids:
            db.add(
                WeeklyLogItem(
                    weekly_log_id=log.id,
                    curriculum_item_id=item_id,
                    day_index=None,
                )
            )
        for day_idx, day_item_ids in sorted((day_items or {}).items()):
            for item_id in day_item_ids:
                db.add(
                    WeeklyLogItem(
                        weekly_log_id=log.id,
                        curriculum_item_id=item_id,
                        day_index=day_idx,
                    )
                )
        await db.flush()
        await db.refresh(log, attribute_names=["log_items"])
        return log

    @staticmethod
    async def get_latest_published_log_for_student(
        db: AsyncSession, student_id: uuid.UUID
    ) -> tuple[WeeklyClassLog, Course, CourseEnrollment] | None:
        """Return the most recent published WeeklyClassLog for a student's course."""
        stmt = (
            select(WeeklyClassLog, Course, CourseEnrollment)
            .join(Course, WeeklyClassLog.course_id == Course.id)
            .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
            .where(
                CourseEnrollment.student_id == student_id,
                CourseEnrollment.status == EnrollmentStatus.ACTIVE,
                Course.is_active.is_(True),
                WeeklyClassLog.status == WeeklyLogStatus.PUBLISHED,
            )
            .options(
                selectinload(WeeklyClassLog.log_items).selectinload(
                    WeeklyLogItem.curriculum_item
                ),
                selectinload(Course.curriculum_profile),
            )
            .order_by(
                WeeklyClassLog.week_start_date.desc(),
                WeeklyClassLog.published_at.desc(),
            )
            .limit(1)
        )
        result = await db.execute(stmt)
        row = result.first()
        if row is None:
            return None
        return (row[0], row[1], row[2])

    @staticmethod
    async def get_by_id_with_course_and_items(
        db: AsyncSession, log_id: uuid.UUID
    ) -> WeeklyClassLog | None:
        """Fetch WeeklyClassLog with course, profile, and linked CurriculumItems."""
        stmt = (
            select(WeeklyClassLog)
            .where(WeeklyClassLog.id == log_id)
            .options(
                selectinload(WeeklyClassLog.log_items).selectinload(
                    WeeklyLogItem.curriculum_item
                ),
                selectinload(WeeklyClassLog.course).selectinload(
                    Course.curriculum_profile
                ),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def replace_log_items(
        db: AsyncSession,
        log: WeeklyClassLog,
        curriculum_item_ids: list[uuid.UUID],
        day_items: dict[int, list[uuid.UUID]] | None = None,
    ) -> None:
        """Replace linked week-level and per-day curriculum items on a WeeklyClassLog."""
        log.log_items.clear()
        await db.flush()
        for item_id in curriculum_item_ids:
            log.log_items.append(
                WeeklyLogItem(
                    weekly_log_id=log.id,
                    curriculum_item_id=item_id,
                    day_index=None,
                )
            )
        for day_idx, day_item_ids in sorted((day_items or {}).items()):
            for item_id in day_item_ids:
                log.log_items.append(
                    WeeklyLogItem(
                        weekly_log_id=log.id,
                        curriculum_item_id=item_id,
                        day_index=day_idx,
                    )
                )
        await db.flush()


class HomeworkPackRepository:
    """Data access layer for persisted student HomeworkPack records."""

    @staticmethod
    async def get_by_id(
        db: AsyncSession, pack_id: uuid.UUID
    ) -> HomeworkPack | None:
        """Fetch a HomeworkPack by UUID with course/profile metadata eager-loaded."""
        stmt = (
            select(HomeworkPack)
            .where(HomeworkPack.id == pack_id)
            .options(
                selectinload(HomeworkPack.weekly_log)
                .selectinload(WeeklyClassLog.course)
                .selectinload(Course.curriculum_profile),
                selectinload(HomeworkPack.course).selectinload(
                    Course.curriculum_profile
                ),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_pending_reinforcements_for_student(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
    ) -> list[HomeworkPack]:
        """List active/pending reinforcement packs assigned to a student."""
        stmt = (
            select(HomeworkPack)
            .where(
                HomeworkPack.student_id == student_id,
                HomeworkPack.pack_type == HomeworkPackKind.REINFORCEMENT,
                HomeworkPack.status.in_(
                    (HomeworkPackStatus.READY, HomeworkPackStatus.IN_PROGRESS)
                ),
            )
            .options(
                selectinload(HomeworkPack.course).selectinload(
                    Course.curriculum_profile
                )
            )
            .order_by(HomeworkPack.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_by_key(
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
        day_index: int,
    ) -> HomeworkPack | None:
        """Fetch a HomeworkPack by its idempotency key (log, student, day_index)."""
        stmt = select(HomeworkPack).where(
            HomeworkPack.weekly_log_id == weekly_log_id,
            HomeworkPack.student_id == student_id,
            HomeworkPack.day_index == day_index,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_for_student_week(
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
    ) -> list[HomeworkPack]:
        """List all persisted HomeworkPacks for a student in a week ordered by day."""
        stmt = (
            select(HomeworkPack)
            .where(
                HomeworkPack.weekly_log_id == weekly_log_id,
                HomeworkPack.student_id == student_id,
            )
            .order_by(HomeworkPack.day_index.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_for_weekly_log(
        db: AsyncSession, weekly_log_id: uuid.UUID
    ) -> list[HomeworkPack]:
        """List all HomeworkPacks created for a WeeklyClassLog."""
        stmt = (
            select(HomeworkPack)
            .where(HomeworkPack.weekly_log_id == weekly_log_id)
            .order_by(HomeworkPack.day_index.asc(), HomeworkPack.created_at.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_pack(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        weekly_log_id: uuid.UUID,
        pack_type: HomeworkPackKind,
        day_index: int,
        target_date: date,
        band_snapshot: LearningBand,
        pack_title: str = "",
        estimated_minutes: int = 10,
        exercises_json: list[dict[str, object]] | None = None,
        prompt_version: str | None = None,
        model_used: str | None = None,
        token_usage_json: dict[str, object] | None = None,
        error_message: str | None = None,
        status: HomeworkPackStatus = HomeworkPackStatus.PENDING,
    ) -> HomeworkPack:
        """Insert a new HomeworkPack row and flush without committing."""
        pack = HomeworkPack(
            student_id=student_id,
            weekly_log_id=weekly_log_id,
            pack_type=pack_type,
            day_index=day_index,
            target_date=target_date,
            band_snapshot=band_snapshot,
            pack_title=pack_title,
            estimated_minutes=estimated_minutes,
            exercises_json=exercises_json or [],
            prompt_version=prompt_version,
            model_used=model_used,
            token_usage_json=token_usage_json,
            error_message=error_message,
            status=status,
        )
        db.add(pack)
        await db.flush()
        return pack


class WeeklyAccessTokenRepository:
    """Data access layer for SHA-256 hashed weekly student magic links."""

    @staticmethod
    async def get_by_log_and_student(
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
    ) -> WeeklyAccessToken | None:
        """Fetch existing WeeklyAccessToken for a (weekly_log, student) pair."""
        stmt = select(WeeklyAccessToken).where(
            WeeklyAccessToken.weekly_log_id == weekly_log_id,
            WeeklyAccessToken.student_id == student_id,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_token_hash(
        db: AsyncSession, token_hash: str
    ) -> WeeklyAccessToken | None:
        """Look up a WeeklyAccessToken by its SHA-256 hex digest with related graph."""
        stmt = (
            select(WeeklyAccessToken)
            .where(WeeklyAccessToken.token_hash == token_hash)
            .options(
                selectinload(WeeklyAccessToken.student),
                selectinload(WeeklyAccessToken.weekly_log).selectinload(
                    WeeklyClassLog.log_items
                ).selectinload(WeeklyLogItem.curriculum_item),
                selectinload(WeeklyAccessToken.weekly_log)
                .selectinload(WeeklyClassLog.course)
                .selectinload(Course.curriculum_profile),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def create_token(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        weekly_log_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> WeeklyAccessToken:
        """Create a WeeklyAccessToken row and flush without committing."""
        record = WeeklyAccessToken(
            student_id=student_id,
            weekly_log_id=weekly_log_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(record)
        await db.flush()
        return record

    @staticmethod
    async def touch_last_used(
        db: AsyncSession, record: WeeklyAccessToken
    ) -> WeeklyAccessToken:
        """Record UTC timestamp of the most recent valid token access."""
        record.last_used_at = datetime.now(UTC)
        await db.flush()
        return record


class HomeworkAttemptRepository:
    """Data access layer for auditable student HomeworkAttempt records."""

    @staticmethod
    async def list_for_pack(
        db: AsyncSession, pack_id: uuid.UUID
    ) -> list[HomeworkAttempt]:
        """List all attempts recorded for a HomeworkPack ordered chronologically."""
        stmt = (
            select(HomeworkAttempt)
            .where(HomeworkAttempt.pack_id == pack_id)
            .order_by(
                HomeworkAttempt.created_at.asc(),
                HomeworkAttempt.attempt_number.asc(),
            )
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_for_exercise(
        db: AsyncSession,
        *,
        pack_id: uuid.UUID,
        exercise_id: str,
    ) -> list[HomeworkAttempt]:
        """List existing attempts for a specific exercise within a pack."""
        stmt = (
            select(HomeworkAttempt)
            .where(
                HomeworkAttempt.pack_id == pack_id,
                HomeworkAttempt.exercise_id == exercise_id,
            )
            .order_by(HomeworkAttempt.attempt_number.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_for_student_week(
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
    ) -> list[HomeworkAttempt]:
        """List all attempts across all packs for a student in a weekly log."""
        stmt = (
            select(HomeworkAttempt)
            .join(HomeworkPack, HomeworkAttempt.pack_id == HomeworkPack.id)
            .where(
                HomeworkPack.weekly_log_id == weekly_log_id,
                HomeworkPack.student_id == student_id,
            )
            .order_by(HomeworkAttempt.created_at.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_attempt(
        db: AsyncSession,
        *,
        pack_id: uuid.UUID,
        exercise_id: str,
        curriculum_item_id: uuid.UUID | None,
        student_answer_json: dict[str, object],
        is_correct: bool,
        attempt_number: int,
        response_time_ms: int,
    ) -> HomeworkAttempt:
        """Insert a HomeworkAttempt row and flush without committing."""
        attempt = HomeworkAttempt(
            pack_id=pack_id,
            exercise_id=exercise_id,
            curriculum_item_id=curriculum_item_id,
            student_answer_json=student_answer_json,
            is_correct=is_correct,
            attempt_number=attempt_number,
            response_time_ms=response_time_ms,
        )
        db.add(attempt)
        await db.flush()
        return attempt


class StudentGamificationRepository:
    """Data access layer for 1:1 StudentGamificationStats records."""

    @staticmethod
    async def get_by_student_id(
        db: AsyncSession, student_id: uuid.UUID
    ) -> StudentGamificationStats | None:
        """Fetch a student's gamification stats if present."""
        stmt = select(StudentGamificationStats).where(
            StudentGamificationStats.student_id == student_id
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_or_create(
        db: AsyncSession, student_id: uuid.UUID
    ) -> StudentGamificationStats:
        """Fetch existing StudentGamificationStats or create zero-initialized row."""
        existing = await StudentGamificationRepository.get_by_student_id(
            db, student_id=student_id
        )
        if existing is not None:
            return existing

        stats = StudentGamificationStats(
            student_id=student_id,
            current_streak=0,
            longest_streak=0,
            total_stars=0,
            badges_json=[],
            last_practice_date=None,
        )
        db.add(stats)
        await db.flush()
        return stats


class StudentConceptMasteryRepository:
    """Data access layer for per-student spaced-repetition (SRS) mastery records."""

    @staticmethod
    async def get_by_student_and_item(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        curriculum_item_id: uuid.UUID,
    ) -> StudentConceptMastery | None:
        """Fetch existing SRS mastery row for (student_id, curriculum_item_id)."""
        stmt = select(StudentConceptMastery).where(
            StudentConceptMastery.student_id == student_id,
            StudentConceptMastery.curriculum_item_id == curriculum_item_id,
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_or_create(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        curriculum_item_id: uuid.UUID,
        default_next_review_at: datetime,
    ) -> StudentConceptMastery:
        """Fetch existing mastery row or initialize a neutral baseline row."""
        existing = await StudentConceptMasteryRepository.get_by_student_and_item(
            db,
            student_id=student_id,
            curriculum_item_id=curriculum_item_id,
        )
        if existing is not None:
            return existing

        record = StudentConceptMastery(
            student_id=student_id,
            curriculum_item_id=curriculum_item_id,
            mastery_score=50.0,
            consecutive_correct=0,
            total_attempts=0,
            total_errors=0,
            interval_days=1,
            next_review_at=default_next_review_at,
            last_practiced_at=None,
        )
        db.add(record)
        await db.flush()
        return record

    @staticmethod
    async def list_due_for_student(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        reference_time: datetime,
        limit: int = 3,
    ) -> list[tuple[StudentConceptMastery, CurriculumItem]]:
        """List due SRS items (next_review_at <= reference_time) weakest first."""
        stmt = (
            select(StudentConceptMastery, CurriculumItem)
            .join(
                CurriculumItem,
                StudentConceptMastery.curriculum_item_id == CurriculumItem.id,
            )
            .where(
                StudentConceptMastery.student_id == student_id,
                StudentConceptMastery.next_review_at <= reference_time,
            )
            .order_by(
                StudentConceptMastery.mastery_score.asc(),
                StudentConceptMastery.next_review_at.asc(),
            )
            .limit(limit)
        )
        result = await db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]
