import uuid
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


class WeeklyClassLogRepository:
    """Data access layer for teacher WeeklyClassLog entries and linked items."""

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
