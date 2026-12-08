"""Asynchronous Celery tasks for Agente 3 Homework pack generation (HW-BE-03)."""

import asyncio
import uuid
from typing import Any

from app.core.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.core.logging import logger
from app.homework.pack_service import HomeworkPackGenerationService
from app.homework.repositories import (
    CourseHomeworkRepository,
    WeeklyClassLogRepository,
)


async def _run_generate_initial_weekly_packs(
    weekly_log_id: uuid.UUID,
) -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        service = HomeworkPackGenerationService
        batch_result = await service.generate_initial_weekly_packs(
            session,
            weekly_log_id=weekly_log_id,
        )
        return batch_result.to_summary_dict()


async def _run_generate_student_day_pack(
    weekly_log_id: uuid.UUID,
    student_id: uuid.UUID,
    day_index: int,
) -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        log = await WeeklyClassLogRepository.get_by_id_with_course_and_items(
            session, log_id=weekly_log_id
        )
        if log is None or log.course is None:
            return {
                "weekly_log_id": str(weekly_log_id),
                "day_index": day_index,
                "status": "not_found",
            }
        enrollment = await CourseHomeworkRepository.get_enrollment(
            session,
            course_id=log.course_id,
            student_id=student_id,
        )
        if enrollment is None:
            return {
                "weekly_log_id": str(weekly_log_id),
                "day_index": day_index,
                "status": "enrollment_not_found",
            }
        pack = await HomeworkPackGenerationService.ensure_day_pack_for_student(
            session,
            weekly_log=log,
            course=log.course,
            student_id=student_id,
            learning_band=enrollment.learning_band,
            day_index=day_index,
            enqueue_async_on_failure=False,
        )
        return {
            "weekly_log_id": str(weekly_log_id),
            "day_index": day_index,
            "pack_id": str(pack.id) if pack is not None else None,
            "status": pack.status.value if pack is not None else "unavailable",
        }


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.generate_initial_weekly_packs",
    bind=True,
    max_retries=2,
    default_retry_delay=15,
)
def generate_initial_weekly_packs(
    self: Any,
    weekly_log_id: str,
) -> dict[str, Any]:
    """Generate WeeklyAccessTokens and Day-1 HomeworkPacks upon weekly log publish."""
    parsed_log_id = uuid.UUID(weekly_log_id)
    logger.info(
        "Starting Celery task generate_initial_weekly_packs",
        extra={"weekly_log_id": weekly_log_id},
    )
    try:
        return asyncio.run(_run_generate_initial_weekly_packs(parsed_log_id))
    except Exception as exc:
        logger.error(
            "Error in Celery task generate_initial_weekly_packs",
            extra={
                "weekly_log_id": weekly_log_id,
                "error_type": type(exc).__name__,
            },
        )
        raise self.retry(exc=exc) from exc


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.generate_student_day_pack",
    bind=True,
    max_retries=2,
    default_retry_delay=15,
)
def generate_student_day_pack(
    self: Any,
    weekly_log_id: str,
    student_id: str,
    day_index: int,
) -> dict[str, Any]:
    """Controlled async fallback task generating a missing student day pack."""
    parsed_log_id = uuid.UUID(weekly_log_id)
    parsed_student_id = uuid.UUID(student_id)
    try:
        return asyncio.run(
            _run_generate_student_day_pack(
                parsed_log_id,
                parsed_student_id,
                day_index,
            )
        )
    except Exception as exc:
        logger.error(
            "Error in Celery task generate_student_day_pack",
            extra={
                "weekly_log_id": weekly_log_id,
                "day_index": day_index,
                "error_type": type(exc).__name__,
            },
        )
        raise self.retry(exc=exc) from exc
