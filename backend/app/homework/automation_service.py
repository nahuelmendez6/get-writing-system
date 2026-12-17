"""Autonomous weekly jobs: nightly SRS packs, teacher alerts, Sunday family reports."""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.consumption import ConsumptionManager
from app.core.logging import logger
from app.homework.ai_client import (
    FamilySummaryAIClientProtocol,
    HomeworkAIClientProtocol,
    HomeworkAIServiceClient,
    HomeworkAIServiceError,
)
from app.homework.exercise_schemas import FamilySummaryRequest
from app.homework.models import (
    CurriculumItem,
    FamilySummaryStatus,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    TeacherAlert,
    TeacherAlertSeverity,
    TeacherAlertType,
    WeeklyClassLog,
    WeeklyFamilySummary,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    _infer_provider_from_model,
    generate_raw_access_token,
    hash_access_token,
)
from app.homework.repositories import (
    CourseHomeworkRepository,
    CurriculumRepository,
    HomeworkAttemptRepository,
    HomeworkPackRepository,
    StudentGamificationRepository,
    WeeklyClassLogRepository,
)
from app.models.academic import Course
from app.schemas.consumption import TokenUsageCreate

AlertEvaluationMode = Literal["midweek", "end_of_week"]

HIGH_ERROR_STUDENT_THRESHOLD = 0.60
HIGH_ERROR_STUDENT_MIN_ATTEMPTS = 3
HIGH_ERROR_GROUP_CLASS_RATIO = 0.40


def format_spanish_week_label(week_start_date: date) -> str:
    """Format a Monday week_start_date into a human-friendly Spanish label."""
    months = (
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    )
    friday = week_start_date + timedelta(days=4)
    if week_start_date.month == friday.month:
        return (
            f"Semana del {week_start_date.day} al {friday.day} de "
            f"{months[friday.month - 1]}"
        )
    return (
        f"Semana del {week_start_date.day} de {months[week_start_date.month - 1]} "
        f"al {friday.day} de {months[friday.month - 1]}"
    )


async def _list_published_logs_for_week(
    db: AsyncSession,
    *,
    week_start_date: date,
) -> list[WeeklyClassLog]:
    stmt = (
        select(WeeklyClassLog)
        .join(Course, WeeklyClassLog.course_id == Course.id)
        .where(
            WeeklyClassLog.status == WeeklyLogStatus.PUBLISHED,
            WeeklyClassLog.week_start_date == week_start_date,
            Course.is_active.is_(True),
        )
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
    return list(result.scalars().all())


def resolve_monday_for_date(target_date: date) -> date:
    """Snap any date to the Monday of its ISO week."""
    return target_date - timedelta(days=target_date.weekday())


class HomeworkAutomationService:
    """Idempotent Celery Beat automation jobs for Agente 3 (HW-BE-06)."""

    @staticmethod
    async def run_nightly_pack_pregeneration(
        db: AsyncSession,
        *,
        target_date: date | None = None,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> dict[str, Any]:
        """Pregenerate Tue-Fri daily/friday_quiz packs incorporating updated SRS."""
        effective_date = target_date or datetime.now(UTC).date()
        weekday_idx = effective_date.weekday()  # 0=Mon .. 4=Fri
        day_index = weekday_idx + 1
        if day_index < 1 or day_index > 5:
            return {
                "target_date": effective_date.isoformat(),
                "status": "skipped_weekend",
                "logs_processed": 0,
                "packs_ready": 0,
                "packs_pending_or_failed": 0,
            }

        week_monday = resolve_monday_for_date(effective_date)
        logs = await _list_published_logs_for_week(db, week_start_date=week_monday)

        packs_ready = 0
        packs_failed = 0
        for log in logs:
            if log.course is None:
                continue
            if day_index not in log.published_days:
                continue
            enrollments = await CourseHomeworkRepository.list_active_enrollments(
                db, course_id=log.course_id
            )
            for enrollment, student in enrollments:
                pack = await HomeworkPackGenerationService.ensure_day_pack_for_student(
                    db,
                    weekly_log=log,
                    course=log.course,
                    student_id=student.id,
                    learning_band=enrollment.learning_band,
                    day_index=day_index,
                    ai_client=ai_client,
                    enqueue_async_on_failure=False,
                )
                if pack is not None and pack.status in (
                    HomeworkPackStatus.READY,
                    HomeworkPackStatus.IN_PROGRESS,
                    HomeworkPackStatus.COMPLETED,
                ):
                    packs_ready += 1
                else:
                    packs_failed += 1

        summary = {
            "target_date": effective_date.isoformat(),
            "day_index": day_index,
            "pack_kind": (
                HomeworkPackKind.FRIDAY_QUIZ.value
                if day_index == 5
                else HomeworkPackKind.DAILY.value
            ),
            "status": "completed",
            "logs_processed": len(logs),
            "packs_ready": packs_ready,
            "packs_pending_or_failed": packs_failed,
        }
        logger.info("Nightly homework pack pre-generation completed", extra=summary)
        return summary

    @staticmethod
    async def _upsert_alert_idempotent(
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID | None,
        curriculum_item_id: uuid.UUID | None,
        alert_type: TeacherAlertType,
        severity: TeacherAlertSeverity,
        message: str,
        payload_json: dict[str, Any],
    ) -> tuple[TeacherAlert, bool]:
        stmt = select(TeacherAlert).where(
            TeacherAlert.weekly_log_id == weekly_log_id,
            TeacherAlert.alert_type == alert_type,
        )
        if student_id is None:
            stmt = stmt.where(TeacherAlert.student_id.is_(None))
        else:
            stmt = stmt.where(TeacherAlert.student_id == student_id)

        if curriculum_item_id is None:
            stmt = stmt.where(TeacherAlert.curriculum_item_id.is_(None))
        else:
            stmt = stmt.where(
                TeacherAlert.curriculum_item_id == curriculum_item_id
            )

        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.severity = severity
            existing.message = message
            existing.payload_json = payload_json
            await db.flush()
            return existing, False

        alert = TeacherAlert(
            course_id=course_id,
            weekly_log_id=weekly_log_id,
            student_id=student_id,
            curriculum_item_id=curriculum_item_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            payload_json=payload_json,
        )
        db.add(alert)
        await db.flush()
        return alert, True

    @classmethod
    async def evaluate_weekly_alerts(
        cls,
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        mode: AlertEvaluationMode = "midweek",
    ) -> dict[str, Any]:
        """Detect inactive_student, high_error_student, and high_error_group alerts."""
        log = await WeeklyClassLogRepository.get_by_id_with_course_and_items(
            db, log_id=weekly_log_id
        )
        if log is None or log.status != WeeklyLogStatus.PUBLISHED:
            return {
                "weekly_log_id": str(weekly_log_id),
                "mode": mode,
                "alerts_created": 0,
                "alerts_updated": 0,
            }

        enrollments = await CourseHomeworkRepository.list_active_enrollments(
            db, course_id=log.course_id
        )
        if not enrollments:
            return {
                "weekly_log_id": str(weekly_log_id),
                "mode": mode,
                "alerts_created": 0,
                "alerts_updated": 0,
            }

        packs = await HomeworkPackRepository.list_for_weekly_log(
            db, weekly_log_id=log.id
        )
        packs_by_student: dict[uuid.UUID, list[HomeworkPack]] = defaultdict(list)
        for pack in packs:
            packs_by_student[pack.student_id].append(pack)

        # Fetch all attempts for this weekly log in one pass
        all_attempts: list[tuple[uuid.UUID, HomeworkAttempt]] = []
        for _enrollment, student in enrollments:
            stu_attempts = await HomeworkAttemptRepository.list_for_student_week(
                db, weekly_log_id=log.id, student_id=student.id
            )
            for att in stu_attempts:
                all_attempts.append((student.id, att))

        # Index CurriculumItems referenced in attempts
        item_ids = list(
            {
                att.curriculum_item_id
                for _sid, att in all_attempts
                if att.curriculum_item_id is not None
            }
        )
        items_by_id: dict[uuid.UUID, CurriculumItem] = {
            item.id: item
            for item in await CurriculumRepository.get_items_by_ids(db, item_ids)
        }

        created_count = 0
        updated_count = 0

        # Track per-student & per-item errors for individual and group alerts
        student_item_counts: dict[tuple[uuid.UUID, uuid.UUID], list[int]] = defaultdict(
            lambda: [0, 0]
        )
        group_failing_students_by_item: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(
            set
        )
        for sid, att in all_attempts:
            if att.curriculum_item_id is None:
                continue
            counts = student_item_counts[(sid, att.curriculum_item_id)]
            counts[1] += 1  # total attempts
            if not att.is_correct:
                counts[0] += 1  # errors
                group_failing_students_by_item[att.curriculum_item_id].add(sid)

        # 1. inactive_student alerts
        for _enrollment, student in enrollments:
            stu_packs = packs_by_student.get(student.id, [])
            days_practiced = len(
                {
                    p.day_index
                    for p in stu_packs
                    if p.status
                    in (HomeworkPackStatus.IN_PROGRESS, HomeworkPackStatus.COMPLETED)
                }
            )
            is_inactive = (
                days_practiced == 0
                if mode == "midweek"
                else days_practiced < 2
            )
            if is_inactive:
                severity = (
                    TeacherAlertSeverity.HIGH
                    if (mode == "end_of_week" and days_practiced == 0)
                    else TeacherAlertSeverity.WARNING
                )
                msg = (
                    f"{student.first_name} lleva 0 días practicados a mitad de semana."
                    if mode == "midweek"
                    else (
                        f"{student.first_name} cerró la semana con solo "
                        f"{days_practiced} día(s) practicado(s)."
                    )
                )
                _, is_new = await cls._upsert_alert_idempotent(
                    db,
                    course_id=log.course_id,
                    weekly_log_id=log.id,
                    student_id=student.id,
                    curriculum_item_id=None,
                    alert_type=TeacherAlertType.INACTIVE_STUDENT,
                    severity=severity,
                    message=msg,
                    payload_json={
                        "mode": mode,
                        "days_practiced": days_practiced,
                    },
                )
                if is_new:
                    created_count += 1
                else:
                    updated_count += 1

        # 2. high_error_student alerts (> 60% error rate with >= 3 attempts)
        students_by_id = {student.id: student for _enr, student in enrollments}
        for (sid, item_id), (errors, total) in student_item_counts.items():
            if total < HIGH_ERROR_STUDENT_MIN_ATTEMPTS:
                continue
            error_rate = errors / total
            if error_rate > HIGH_ERROR_STUDENT_THRESHOLD:
                item_obj = items_by_id.get(item_id)
                student_obj = students_by_id.get(sid)
                item_label = item_obj.title if item_obj is not None else str(item_id)
                stu_label = (
                    student_obj.first_name if student_obj is not None else "Alumno"
                )
                pct = round(error_rate * 100.0, 1)
                severity = (
                    TeacherAlertSeverity.HIGH
                    if error_rate >= 0.80
                    else TeacherAlertSeverity.WARNING
                )
                _, is_new = await cls._upsert_alert_idempotent(
                    db,
                    course_id=log.course_id,
                    weekly_log_id=log.id,
                    student_id=sid,
                    curriculum_item_id=item_id,
                    alert_type=TeacherAlertType.HIGH_ERROR_STUDENT,
                    severity=severity,
                    message=(
                        f"{stu_label} presenta un {pct}% de error en '{item_label}' "
                        f"({errors}/{total} intentos)."
                    ),
                    payload_json={
                        "errors": errors,
                        "total_attempts": total,
                        "error_rate_pct": pct,
                        "curriculum_item_code": (
                            item_obj.code if item_obj is not None else None
                        ),
                    },
                )
                if is_new:
                    created_count += 1
                else:
                    updated_count += 1

        # 3. high_error_group alerts (> 40% of active class failing same item)
        class_size = len(enrollments)
        for item_id, failing_sids in group_failing_students_by_item.items():
            ratio = len(failing_sids) / class_size
            if ratio > HIGH_ERROR_GROUP_CLASS_RATIO:
                item_obj = items_by_id.get(item_id)
                item_label = item_obj.title if item_obj is not None else str(item_id)
                pct = round(ratio * 100.0, 1)
                _, is_new = await cls._upsert_alert_idempotent(
                    db,
                    course_id=log.course_id,
                    weekly_log_id=log.id,
                    student_id=None,
                    curriculum_item_id=item_id,
                    alert_type=TeacherAlertType.HIGH_ERROR_GROUP,
                    severity=TeacherAlertSeverity.HIGH,
                    message=(
                        f"El {pct}% de la clase ({len(failing_sids)}/{class_size}) "
                        f"falló '{item_label}'. Recomendado repasar en clase."
                    ),
                    payload_json={
                        "failing_students_count": len(failing_sids),
                        "class_size": class_size,
                        "class_error_pct": pct,
                        "curriculum_item_code": (
                            item_obj.code if item_obj is not None else None
                        ),
                    },
                )
                if is_new:
                    created_count += 1
                else:
                    updated_count += 1

        await db.commit()
        return {
            "weekly_log_id": str(weekly_log_id),
            "mode": mode,
            "alerts_created": created_count,
            "alerts_updated": updated_count,
        }

    @classmethod
    async def evaluate_active_weekly_alerts(
        cls,
        db: AsyncSession,
        *,
        mode: AlertEvaluationMode,
        reference_date: date | None = None,
    ) -> dict[str, Any]:
        """Evaluate alerts across all published logs of the active ISO week."""
        effective_date = reference_date or datetime.now(UTC).date()
        week_monday = resolve_monday_for_date(effective_date)
        logs = await _list_published_logs_for_week(db, week_start_date=week_monday)
        total_created = 0
        total_updated = 0
        for log in logs:
            res = await cls.evaluate_weekly_alerts(db, weekly_log_id=log.id, mode=mode)
            total_created += int(res["alerts_created"])
            total_updated += int(res["alerts_updated"])
        return {
            "mode": mode,
            "week_start_date": week_monday.isoformat(),
            "logs_evaluated": len(logs),
            "alerts_created": total_created,
            "alerts_updated": total_updated,
        }

    @classmethod
    async def generate_weekly_family_summaries(
        cls,
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        ai_client: FamilySummaryAIClientProtocol | None = None,
    ) -> dict[str, Any]:
        """Generate idempotent Spanish WeeklyFamilySummary rows for a weekly log."""
        log = await WeeklyClassLogRepository.get_by_id_with_course_and_items(
            db, log_id=weekly_log_id
        )
        if log is None or log.status != WeeklyLogStatus.PUBLISHED or log.course is None:
            return {
                "weekly_log_id": str(weekly_log_id),
                "summaries_created": 0,
                "summaries_skipped_existing": 0,
                "summaries_failed": 0,
            }

        course = log.course
        enrollments = await CourseHomeworkRepository.list_active_enrollments(
            db, course_id=course.id
        )
        weekly_items = [
            link.curriculum_item
            for link in log.log_items
            if link.curriculum_item is not None
        ]
        topics_covered = [item.title for item in weekly_items] or [course.name]
        traps_by_code: dict[str, list[str]] = {}
        for item in weekly_items:
            traps_by_code[item.code] = [
                str(t) for t in (item.common_traps or []) if str(t).strip()
            ]

        level_name = (
            course.curriculum_profile.name
            if course.curriculum_profile is not None
            else course.level
        )
        week_label = format_spanish_week_label(log.week_start_date)
        client: FamilySummaryAIClientProtocol = ai_client or HomeworkAIServiceClient()

        created = 0
        skipped = 0
        failed = 0
        issued_share_tokens: dict[str, str] = {}

        for _enrollment, student in enrollments:
            existing_stmt = select(WeeklyFamilySummary).where(
                WeeklyFamilySummary.weekly_log_id == log.id,
                WeeklyFamilySummary.student_id == student.id,
            )
            existing = (await db.execute(existing_stmt)).scalar_one_or_none()
            if existing is not None:
                skipped += 1
                continue

            stu_packs = await HomeworkPackRepository.list_for_student_week(
                db, weekly_log_id=log.id, student_id=student.id
            )
            completed_packs = [
                p for p in stu_packs if p.status == HomeworkPackStatus.COMPLETED
            ]
            days_practiced = len({p.day_index for p in completed_packs})
            total_minutes = sum(p.estimated_minutes for p in completed_packs)

            stats = await StudentGamificationRepository.get_by_student_id(
                db, student_id=student.id
            )
            current_streak = stats.current_streak if stats is not None else 0

            friday_pack = next(
                (p for p in stu_packs if p.pack_type == HomeworkPackKind.FRIDAY_QUIZ),
                None,
            )
            friday_score: float | None = None
            mastered_topics: list[str] = []
            review_topics: list[str] = []
            if friday_pack is not None and friday_pack.quiz_result_json:
                raw_score = friday_pack.quiz_result_json.get("total_score_pct")
                if isinstance(raw_score, (int, float)):
                    friday_score = float(raw_score)
                mastered_topics = [
                    str(entry.get("title", ""))
                    for entry in friday_pack.quiz_result_json.get("lo_que_dominas", [])
                    if entry.get("title")
                ]
                review_topics = [
                    str(entry.get("title", ""))
                    for entry in friday_pack.quiz_result_json.get("lo_que_repasar", [])
                    if entry.get("title")
                ]

            common_traps_hit: list[str] = []
            stu_attempts = await HomeworkAttemptRepository.list_for_student_week(
                db, weekly_log_id=log.id, student_id=student.id
            )
            failed_item_ids = {
                att.curriculum_item_id
                for att in stu_attempts
                if not att.is_correct and att.curriculum_item_id is not None
            }
            for item in weekly_items:
                if item.id in failed_item_ids:
                    common_traps_hit.extend(traps_by_code.get(item.code, [])[:1])

            summary_req = FamilySummaryRequest(
                student_first_name=student.first_name,
                level_name=level_name,
                week_label=week_label,
                days_practiced=days_practiced,
                total_minutes=total_minutes,
                current_streak=current_streak,
                topics_covered=topics_covered,
                friday_quiz_score=friday_score,
                mastered_topics=mastered_topics,
                review_topics=review_topics,
                common_traps_hit=common_traps_hit[:5],
                language="es",
            )

            try:
                output = await client.generate_family_summary(summary_req)
            except HomeworkAIServiceError:
                failed += 1
                continue

            # Record BE-14 token usage
            usage = output.token_usage
            try:
                await ConsumptionManager.record_usage(
                    db,
                    TokenUsageCreate(
                        submission_id=None,
                        operation_type="homework_family_summary",
                        provider=_infer_provider_from_model(output.model_used),
                        model_name=output.model_used,
                        prompt_tokens=usage.input_tokens,
                        completion_tokens=usage.output_tokens,
                        total_tokens=usage.total_tokens,
                        estimated_cost_usd=usage.estimated_cost_usd,
                        metadata_json={
                            "weekly_log_id": str(log.id),
                            "prompt_version": output.prompt_version,
                            "estimated_cost_eur": usage.estimated_cost_eur,
                        },
                    ),
                )
            except Exception:  # pragma: no cover - defensive logging
                logger.warning("Failed to record BE-14 usage for family summary")

            raw_share_token = generate_raw_access_token()
            share_hash = hash_access_token(raw_share_token)
            auto_send = bool(course.auto_send_family_summary)
            initial_status = (
                FamilySummaryStatus.SENT if auto_send else FamilySummaryStatus.DRAFT
            )
            sent_at = datetime.now(UTC) if auto_send else None

            record = WeeklyFamilySummary(
                student_id=student.id,
                weekly_log_id=log.id,
                summary_json={
                    "what_we_worked_on": output.what_we_worked_on,
                    "effort_and_consistency": output.effort_and_consistency,
                    "strengths_and_next_steps": output.strengths_and_next_steps,
                    "home_tip_2min": output.home_tip_2min,
                },
                share_token_hash=share_hash,
                status=initial_status,
                teacher_edited_json=None,
                prompt_version=output.prompt_version,
                model_used=output.model_used,
                token_usage_json=output.token_usage.model_dump(mode="json"),
                sent_at=sent_at,
                opened_at=None,
                open_count=0,
            )
            db.add(record)
            await db.flush()
            issued_share_tokens[str(student.id)] = raw_share_token
            created += 1

        await db.commit()
        return {
            "weekly_log_id": str(weekly_log_id),
            "summaries_created": created,
            "summaries_skipped_existing": skipped,
            "summaries_failed": failed,
            "issued_share_tokens": issued_share_tokens,
        }

    @classmethod
    async def generate_all_sunday_family_summaries(
        cls,
        db: AsyncSession,
        *,
        reference_date: date | None = None,
        ai_client: FamilySummaryAIClientProtocol | None = None,
    ) -> dict[str, Any]:
        """Sunday 11:00 job generating summaries for active published weekly logs."""
        effective_date = reference_date or datetime.now(UTC).date()
        week_monday = resolve_monday_for_date(effective_date)
        logs = await _list_published_logs_for_week(db, week_start_date=week_monday)
        total_created = 0
        total_skipped = 0
        total_failed = 0
        for log in logs:
            res = await cls.generate_weekly_family_summaries(
                db, weekly_log_id=log.id, ai_client=ai_client
            )
            total_created += int(res["summaries_created"])
            total_skipped += int(res["summaries_skipped_existing"])
            total_failed += int(res["summaries_failed"])
        return {
            "week_start_date": week_monday.isoformat(),
            "logs_processed": len(logs),
            "summaries_created": total_created,
            "summaries_skipped_existing": total_skipped,
            "summaries_failed": total_failed,
        }
