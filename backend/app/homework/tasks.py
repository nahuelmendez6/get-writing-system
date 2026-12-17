"""Asynchronous Celery & Celery Beat tasks for Agente 3 Homework (HW-BE-03/06)."""

import asyncio
import uuid
from typing import Any

from app.core.celery_app import celery_app
from app.core.database import task_db_session
from app.core.logging import logger
from app.homework.automation_service import (
    AlertEvaluationMode,
    HomeworkAutomationService,
)
from app.homework.ingestion_service import CurriculumIngestionService
from app.homework.pack_service import HomeworkPackGenerationService
from app.homework.repositories import (
    CourseHomeworkRepository,
    WeeklyClassLogRepository,
)


async def _run_generate_initial_weekly_packs(
    weekly_log_id: uuid.UUID,
    day_indices: list[int] | None = None,
) -> dict[str, Any]:
    async with task_db_session() as session:
        service = HomeworkPackGenerationService
        batch_result = await service.generate_initial_weekly_packs(
            session,
            weekly_log_id=weekly_log_id,
            day_indices=day_indices,
        )
        return batch_result.to_summary_dict()


async def _run_generate_student_day_pack(
    weekly_log_id: uuid.UUID,
    student_id: uuid.UUID,
    day_index: int,
) -> dict[str, Any]:
    async with task_db_session() as session:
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


async def _run_nightly_pregeneration() -> dict[str, Any]:
    async with task_db_session() as session:
        return await HomeworkAutomationService.run_nightly_pack_pregeneration(session)


async def _run_evaluate_alerts(mode: AlertEvaluationMode) -> dict[str, Any]:
    async with task_db_session() as session:
        return await HomeworkAutomationService.evaluate_active_weekly_alerts(
            session, mode=mode
        )


async def _run_sunday_family_summaries() -> dict[str, Any]:
    async with task_db_session() as session:
        return await HomeworkAutomationService.generate_all_sunday_family_summaries(
            session
        )


async def _run_ingest_curriculum_documents(job_id: uuid.UUID) -> dict[str, Any]:
    async with task_db_session() as session:
        return await CurriculumIngestionService.process_ingestion_job(
            session, job_id=job_id
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.generate_initial_weekly_packs",
    bind=True,
    max_retries=2,
    default_retry_delay=15,
)
def generate_initial_weekly_packs(
    self: Any,
    weekly_log_id: str,
    day_indices: list[int] | None = None,
) -> dict[str, Any]:
    """Generate WeeklyAccessTokens and HomeworkPacks for Day 1 or requested days."""
    parsed_log_id = uuid.UUID(weekly_log_id)
    logger.info(
        "Starting Celery task generate_initial_weekly_packs",
        extra={"weekly_log_id": weekly_log_id, "day_indices": day_indices},
    )
    try:
        return asyncio.run(
            _run_generate_initial_weekly_packs(parsed_log_id, day_indices=day_indices)
        )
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


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.nightly_pregenerate_homework_packs",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def nightly_pregenerate_homework_packs(self: Any) -> dict[str, Any]:
    """Celery Beat 03:00 Tue-Fri job pregenerating daily & Friday quiz packs."""
    try:
        return asyncio.run(_run_nightly_pregeneration())
    except Exception as exc:
        logger.error(
            "Error in nightly_pregenerate_homework_packs",
            extra={"error_type": type(exc).__name__},
        )
        raise self.retry(exc=exc) from exc


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.evaluate_homework_teacher_alerts",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def evaluate_homework_teacher_alerts(
    self: Any,
    mode: AlertEvaluationMode = "midweek",
) -> dict[str, Any]:
    """Celery Beat Wed 20:00 / Sat 10:00 job generating idempotent teacher alerts."""
    try:
        return asyncio.run(_run_evaluate_alerts(mode))
    except Exception as exc:
        logger.error(
            "Error in evaluate_homework_teacher_alerts",
            extra={"mode": mode, "error_type": type(exc).__name__},
        )
        raise self.retry(exc=exc) from exc


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.generate_sunday_family_summaries",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
)
def generate_sunday_family_summaries(self: Any) -> dict[str, Any]:
    """Celery Beat Sun 11:00 job generating Spanish weekly family summaries."""
    try:
        return asyncio.run(_run_sunday_family_summaries())
    except Exception as exc:
        logger.error(
            "Error in generate_sunday_family_summaries",
            extra={"error_type": type(exc).__name__},
        )
        raise self.retry(exc=exc) from exc


@celery_app.task(  # type: ignore[untyped-decorator]
    name="homework.ingest_curriculum_documents",
    bind=True,
    max_retries=1,
    default_retry_delay=30,
)
def ingest_curriculum_documents(
    self: Any,
    job_id: str,
) -> dict[str, Any]:
    """Extract and structure uploaded curriculum documents via ai_service (HW-BE-07)."""
    parsed_job_id = uuid.UUID(job_id)
    logger.info(
        "Starting Celery task ingest_curriculum_documents",
        extra={"job_id": job_id},
    )
    return asyncio.run(_run_ingest_curriculum_documents(parsed_job_id))
