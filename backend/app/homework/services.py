import uuid
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.models import CurriculumProfile, WeeklyClassLog
from app.homework.repositories import CurriculumRepository, WeeklyClassLogRepository


class HomeworkCurriculumService:
    """Service layer orchestrating curriculum lookup and weekly class log operations."""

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
