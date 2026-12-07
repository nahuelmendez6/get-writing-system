import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    CurriculumUnit,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.models.academic import Course, CourseEnrollment, CourseTeacher, User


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
        for item_id, log_id, week_date, log_status in result.all():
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
    ) -> WeeklyClassLog:
        """Create a draft WeeklyClassLog and link selected curriculum items."""
        log = WeeklyClassLog(
            course_id=course_id,
            teacher_id=teacher_id,
            week_start_date=week_start_date,
            teacher_notes=teacher_notes,
        )
        db.add(log)
        await db.flush()

        for item_id in curriculum_item_ids:
            db.add(
                WeeklyLogItem(
                    weekly_log_id=log.id,
                    curriculum_item_id=item_id,
                )
            )
        await db.flush()
        await db.refresh(log, attribute_names=["log_items"])
        return log

    @staticmethod
    async def replace_log_items(
        db: AsyncSession,
        log: WeeklyClassLog,
        curriculum_item_ids: list[uuid.UUID],
    ) -> None:
        """Replace linked curriculum items on a WeeklyClassLog cleanly."""
        log.log_items.clear()
        await db.flush()
        for item_id in curriculum_item_ids:
            log.log_items.append(
                WeeklyLogItem(
                    weekly_log_id=log.id,
                    curriculum_item_id=item_id,
                )
            )
        await db.flush()
