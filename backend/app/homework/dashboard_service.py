"""Teacher dashboard, Mirror View, alert resolution, and family report API service."""

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.homework.automation_service import format_spanish_week_label
from app.homework.email_delivery import (
    FamilyEmailSender,
    build_family_report_url,
    format_whatsapp_summary_text,
)
from app.homework.exercise_schemas import ExerciseUnionAdapter
from app.homework.models import (
    FamilySummaryStatus,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    StudentConceptMastery,
    TeacherAlert,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyFamilySummary,
    WeeklyLogStatus,
)
from app.homework.monitoring_schemas import (
    CourseDashboardStudentRowSchema,
    CourseGeneratedPacksResponse,
    CourseHomeworkDashboardResponse,
    DashboardDayCellSchema,
    FamilySummaryBlocksSchema,
    HomeworkPackUpdateRequest,
    HomeworkPackUpdateResponse,
    MirrorAttemptSchema,
    MirrorConceptMasterySchema,
    MirrorPackSchema,
    PublicFamilyReportResponse,
    StudentMirrorViewResponse,
    StudentWeeklyLinkResponse,
    TeacherAlertSchema,
    TeacherHomeworkPackItemSchema,
    WeeklyFamilySummarySendRequest,
    WeeklyFamilySummarySendResponse,
    WeeklyFamilySummaryTeacherSchema,
    WeeklyFamilySummaryUpdateRequest,
)
from app.homework.pack_service import (
    compute_token_expiry,
    generate_raw_access_token,
    hash_access_token,
)
from app.homework.repositories import (
    CourseHomeworkRepository,
    HomeworkAttemptRepository,
    HomeworkPackRepository,
    StudentGamificationRepository,
    WeeklyAccessTokenRepository,
    WeeklyClassLogRepository,
)
from app.homework.services import HomeworkCurriculumService
from app.homework.student_schemas import FridayQuizResultSchema
from app.models.academic import (
    Course,
    CourseTeacher,
    EnrollmentStatus,
    ParentStudentLink,
    User,
    UserRole,
)


def _mastery_color(score: float) -> Literal["red", "amber", "green"]:
    if score >= 80.0:
        return "green"
    if score >= 50.0:
        return "amber"
    return "red"


def _alert_to_schema(alert: TeacherAlert) -> TeacherAlertSchema:
    return TeacherAlertSchema(
        id=alert.id,
        course_id=alert.course_id,
        weekly_log_id=alert.weekly_log_id,
        student_id=alert.student_id,
        student_first_name=(
            alert.student.first_name if alert.student is not None else None
        ),
        curriculum_item_id=alert.curriculum_item_id,
        curriculum_item_code=(
            alert.curriculum_item.code if alert.curriculum_item is not None else None
        ),
        alert_type=alert.alert_type,
        severity=alert.severity,
        message=alert.message,
        payload_json=dict(alert.payload_json or {}),
        resolved_at=alert.resolved_at,
        resolved_by=alert.resolved_by,
        created_at=alert.created_at,
    )


def _summary_to_teacher_schema(
    record: WeeklyFamilySummary,
    *,
    parent_emails: list[str] | None = None,
) -> WeeklyFamilySummaryTeacherSchema:
    original_blocks = FamilySummaryBlocksSchema.model_validate(record.summary_json)
    edited_blocks = (
        FamilySummaryBlocksSchema.model_validate(record.teacher_edited_json)
        if record.teacher_edited_json is not None
        else None
    )
    effective = edited_blocks or original_blocks
    return WeeklyFamilySummaryTeacherSchema(
        id=record.id,
        student_id=record.student_id,
        student_first_name=(
            record.student.first_name if record.student is not None else ""
        ),
        student_full_name=(
            record.student.full_name if record.student is not None else ""
        ),
        parent_emails=list(parent_emails or []),
        weekly_log_id=record.weekly_log_id,
        week_start_date=record.weekly_log.week_start_date,
        status=record.status,
        summary_json=original_blocks,
        teacher_edited_json=edited_blocks,
        effective_summary=effective,
        prompt_version=record.prompt_version,
        model_used=record.model_used,
        sent_at=record.sent_at,
        opened_at=record.opened_at,
        open_count=record.open_count,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


class HomeworkDashboardService:
    """Service layer for HW-BE-06 teacher monitoring, Mirror View & family delivery."""

    @staticmethod
    async def _resolve_weekly_log(
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        weekly_log_id: uuid.UUID | None,
    ) -> WeeklyClassLog:
        if weekly_log_id is not None:
            log = await WeeklyClassLogRepository.get_by_id(db, log_id=weekly_log_id)
            if log is None or log.course_id != course_id:
                raise NotFoundError(
                    message="Parte semanal no encontrado para este curso.",
                    details={
                        "course_id": str(course_id),
                        "weekly_log_id": str(weekly_log_id),
                    },
                )
            return log

        logs = await WeeklyClassLogRepository.list_by_course(db, course_id=course_id)
        if not logs:
            raise NotFoundError(
                message="Este curso todavía no tiene partes semanales.",
                details={"course_id": str(course_id)},
            )
        return logs[0]

    @staticmethod
    async def _list_authorized_course_ids(
        db: AsyncSession, current_user: User
    ) -> list[uuid.UUID] | None:
        """Return None for ADMIN (all courses), or assigned course UUIDs for TEACHER."""
        if current_user.role in (UserRole.SUPERADMIN, UserRole.ADMIN):
            return None
        stmt = (
            select(CourseTeacher.course_id)
            .join(Course, Course.id == CourseTeacher.course_id)
            .where(
                CourseTeacher.teacher_id == current_user.id,
                Course.is_active.is_(True),
            )
        )
        return list((await db.execute(stmt)).scalars().all())

    @classmethod
    async def get_course_dashboard(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        weekly_log_id: uuid.UUID | None,
        current_user: User,
    ) -> CourseHomeworkDashboardResponse:
        """Build student x Mon-Fri matrix with private bands, Quiz scores & alerts."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        log = await cls._resolve_weekly_log(
            db, course_id=course.id, weekly_log_id=weekly_log_id
        )

        roster = await CourseHomeworkRepository.list_course_roster(db, course.id)
        packs = await HomeworkPackRepository.list_for_weekly_log(
            db, weekly_log_id=log.id
        )
        packs_by_student_day: dict[tuple[uuid.UUID, int], HomeworkPack] = {
            (pack.student_id, pack.day_index): pack for pack in packs
        }

        token_stmt = select(WeeklyAccessToken.student_id).where(
            WeeklyAccessToken.weekly_log_id == log.id,
            WeeklyAccessToken.revoked_at.is_(None),
        )
        students_with_tokens = set((await db.execute(token_stmt)).scalars().all())

        alerts_stmt = (
            select(TeacherAlert)
            .where(
                TeacherAlert.course_id == course.id,
                TeacherAlert.weekly_log_id == log.id,
            )
            .options(
                selectinload(TeacherAlert.student),
                selectinload(TeacherAlert.curriculum_item),
            )
            .order_by(
                TeacherAlert.resolved_at.is_not(None),
                TeacherAlert.created_at.desc(),
            )
        )
        alerts = list((await db.execute(alerts_stmt)).scalars().all())
        unresolved_count_by_student: dict[uuid.UUID, int] = defaultdict(int)
        for alert in alerts:
            if alert.resolved_at is None and alert.student_id is not None:
                unresolved_count_by_student[alert.student_id] += 1

        student_rows: list[CourseDashboardStudentRowSchema] = []
        for enrollment, student in roster:
            stats = await StudentGamificationRepository.get_by_student_id(
                db, student_id=student.id
            )
            days: list[DashboardDayCellSchema] = []
            days_practiced = 0
            friday_score: float | None = None

            for day_idx in range(1, 6):
                pack = packs_by_student_day.get((student.id, day_idx))
                target_dt = log.week_start_date + timedelta(days=day_idx - 1)
                default_kind = (
                    HomeworkPackKind.FRIDAY_QUIZ
                    if day_idx == 5
                    else HomeworkPackKind.DAILY
                )
                if pack is not None:
                    if pack.status in (
                        HomeworkPackStatus.IN_PROGRESS,
                        HomeworkPackStatus.COMPLETED,
                    ):
                        days_practiced += 1
                    if (
                        pack.pack_type == HomeworkPackKind.FRIDAY_QUIZ
                        and pack.quiz_result_json
                    ):
                        raw_score = pack.quiz_result_json.get("total_score_pct")
                        if isinstance(raw_score, (int, float)):
                            friday_score = float(raw_score)
                    days.append(
                        DashboardDayCellSchema(
                            day_index=day_idx,
                            target_date=pack.target_date,
                            pack_id=pack.id,
                            pack_type=pack.pack_type,
                            status=pack.status,
                            completed_at=pack.completed_at,
                        )
                    )
                else:
                    days.append(
                        DashboardDayCellSchema(
                            day_index=day_idx,
                            target_date=target_dt,
                            pack_id=None,
                            pack_type=default_kind,
                            status="not_generated",
                            completed_at=None,
                        )
                    )

            student_rows.append(
                CourseDashboardStudentRowSchema(
                    student_id=student.id,
                    first_name=student.first_name,
                    full_name=student.full_name,
                    learning_band=enrollment.learning_band,
                    current_streak=stats.current_streak if stats is not None else 0,
                    total_stars=stats.total_stars if stats is not None else 0,
                    days_practiced=days_practiced,
                    friday_quiz_score=friday_score,
                    active_alerts_count=unresolved_count_by_student.get(student.id, 0),
                    has_weekly_token=student.id in students_with_tokens,
                    days=days,
                )
            )

        return CourseHomeworkDashboardResponse(
            course_id=course.id,
            course_code=course.code,
            course_name=course.name,
            weekly_log_id=log.id,
            week_start_date=log.week_start_date,
            students=student_rows,
            alerts=[_alert_to_schema(a) for a in alerts],
        )

    @classmethod
    async def get_student_mirror(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        student_id: uuid.UUID,
        weekly_log_id: uuid.UUID | None,
        current_user: User,
    ) -> StudentMirrorViewResponse:
        """Teacher Mirror View: full packs, attempts (1 & 2), and SRS mastery table."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        enrollment = await CourseHomeworkRepository.get_enrollment(
            db, course_id=course.id, student_id=student_id
        )
        if enrollment is None:
            raise NotFoundError(
                message="Alumno no matriculado en este curso.",
                details={
                    "course_id": str(course_id),
                    "student_id": str(student_id),
                },
            )
        student = (
            await db.execute(select(User).where(User.id == student_id))
        ).scalar_one_or_none()
        if student is None:
            raise NotFoundError(message="Alumno no encontrado.")

        log = await cls._resolve_weekly_log(
            db, course_id=course.id, weekly_log_id=weekly_log_id
        )

        packs = await HomeworkPackRepository.list_for_student_week(
            db, weekly_log_id=log.id, student_id=student.id
        )
        attempts = await HomeworkAttemptRepository.list_for_student_week(
            db, weekly_log_id=log.id, student_id=student.id
        )
        attempts_by_pack: dict[uuid.UUID, list[HomeworkAttempt]] = defaultdict(list)
        for att in attempts:
            attempts_by_pack[att.pack_id].append(att)

        mirror_packs: list[MirrorPackSchema] = []
        for pack in packs:
            pack_attempts = [
                MirrorAttemptSchema(
                    id=a.id,
                    exercise_id=a.exercise_id,
                    curriculum_item_id=a.curriculum_item_id,
                    student_answer_json=dict(a.student_answer_json or {}),
                    is_correct=a.is_correct,
                    attempt_number=a.attempt_number,
                    response_time_ms=a.response_time_ms,
                    created_at=a.created_at,
                )
                for a in attempts_by_pack.get(pack.id, [])
            ]
            quiz_res = (
                FridayQuizResultSchema.model_validate(pack.quiz_result_json)
                if pack.quiz_result_json is not None
                else None
            )
            mirror_packs.append(
                MirrorPackSchema(
                    id=pack.id,
                    pack_type=pack.pack_type,
                    day_index=pack.day_index,
                    target_date=pack.target_date,
                    band_snapshot=pack.band_snapshot,
                    pack_title=pack.pack_title,
                    estimated_minutes=pack.estimated_minutes,
                    status=pack.status,
                    completed_at=pack.completed_at,
                    prompt_version=pack.prompt_version,
                    model_used=pack.model_used,
                    exercises_json=list(pack.exercises_json or []),
                    friday_quiz_result=quiz_res,
                    attempts=pack_attempts,
                )
            )

        srs_stmt = (
            select(StudentConceptMastery)
            .where(StudentConceptMastery.student_id == student.id)
            .options(selectinload(StudentConceptMastery.curriculum_item))
            .order_by(StudentConceptMastery.mastery_score.asc())
        )
        srs_rows = list((await db.execute(srs_stmt)).scalars().all())
        srs_schemas = [
            MirrorConceptMasterySchema(
                curriculum_item_id=row.curriculum_item_id,
                curriculum_item_code=row.curriculum_item.code,
                curriculum_item_title=row.curriculum_item.title,
                mastery_score=row.mastery_score,
                status_color=_mastery_color(row.mastery_score),
                consecutive_correct=row.consecutive_correct,
                total_attempts=row.total_attempts,
                total_errors=row.total_errors,
                interval_days=row.interval_days,
                next_review_at=row.next_review_at,
                last_practiced_at=row.last_practiced_at,
            )
            for row in srs_rows
        ]

        stats = await StudentGamificationRepository.get_by_student_id(
            db, student_id=student.id
        )

        return StudentMirrorViewResponse(
            course_id=course.id,
            weekly_log_id=log.id,
            week_start_date=log.week_start_date,
            student_id=student.id,
            first_name=student.first_name,
            full_name=student.full_name,
            learning_band=enrollment.learning_band,
            current_streak=stats.current_streak if stats is not None else 0,
            longest_streak=stats.longest_streak if stats is not None else 0,
            total_stars=stats.total_stars if stats is not None else 0,
            badges=list(stats.badges_json or []) if stats is not None else [],
            packs=mirror_packs,
            srs_mastery=srs_schemas,
        )

    @classmethod
    async def list_course_generated_packs(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        weekly_log_id: uuid.UUID | None,
        day_index: int | None,
        current_user: User,
    ) -> CourseGeneratedPacksResponse:
        """List all generated HomeworkPacks for a course week for teacher review/edit."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        log = await cls._resolve_weekly_log(
            db, course_id=course.id, weekly_log_id=weekly_log_id
        )

        stmt = (
            select(HomeworkPack, User)
            .join(User, HomeworkPack.student_id == User.id)
            .where(HomeworkPack.weekly_log_id == log.id)
            .order_by(
                HomeworkPack.day_index.asc(),
                HomeworkPack.band_snapshot.asc(),
                User.full_name.asc(),
            )
        )
        if day_index is not None:
            stmt = stmt.where(HomeworkPack.day_index == day_index)

        rows = list((await db.execute(stmt)).all())
        pack_ids = [row[0].id for row in rows]
        attempt_counts: dict[uuid.UUID, int] = {}
        if pack_ids:
            count_stmt = (
                select(HomeworkAttempt.pack_id, func.count(HomeworkAttempt.id))
                .where(HomeworkAttempt.pack_id.in_(pack_ids))
                .group_by(HomeworkAttempt.pack_id)
            )
            for pid, cnt in (await db.execute(count_stmt)).all():
                attempt_counts[pid] = int(cnt)

        items = [
            TeacherHomeworkPackItemSchema(
                id=pack.id,
                student_id=pack.student_id,
                student_first_name=student.first_name,
                student_full_name=student.full_name,
                weekly_log_id=pack.weekly_log_id,
                course_id=pack.course_id or course.id,
                pack_type=pack.pack_type,
                day_index=pack.day_index,
                target_date=pack.target_date,
                band_snapshot=pack.band_snapshot,
                pack_title=pack.pack_title,
                estimated_minutes=pack.estimated_minutes,
                status=pack.status,
                completed_at=pack.completed_at,
                prompt_version=pack.prompt_version,
                model_used=pack.model_used,
                exercises_json=list(pack.exercises_json or []),
                attempts_count=attempt_counts.get(pack.id, 0),
                updated_at=pack.updated_at,
            )
            for pack, student in rows
        ]

        return CourseGeneratedPacksResponse(
            course_id=course.id,
            course_code=course.code,
            course_name=course.name,
            weekly_log_id=log.id,
            week_start_date=log.week_start_date,
            packs=items,
        )

    @classmethod
    async def update_homework_pack(
        cls,
        db: AsyncSession,
        *,
        pack_id: uuid.UUID,
        payload: HomeworkPackUpdateRequest,
        current_user: User,
    ) -> HomeworkPackUpdateResponse:
        """Validate and persist teacher edits to a generated HomeworkPack."""
        pack = await HomeworkPackRepository.get_by_id(db, pack_id=pack_id)
        if pack is None:
            raise NotFoundError(
                message="Pack de ejercicios no encontrado.",
                details={"pack_id": str(pack_id)},
            )

        resolved_course_id = (
            pack.course_id
            or (pack.weekly_log.course_id if pack.weekly_log is not None else None)
        )
        if resolved_course_id is None:
            raise NotFoundError(
                message="Curso asociado al pack no encontrado.",
                details={"pack_id": str(pack_id)},
            )
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=resolved_course_id, current_user=current_user
        )

        if pack.status == HomeworkPackStatus.COMPLETED:
            raise ConflictError(
                message=(
                    "No se pueden editar los ejercicios de un pack que el alumno "
                    "ya completó."
                ),
                error_code="PACK_ALREADY_COMPLETED",
                details={"pack_id": str(pack.id)},
            )

        # Strictly validate every exercise against the 7 closed archetypes
        validated_exercises: list[dict[str, object]] = []
        seen_ids: set[str] = set()
        validation_errors: list[str] = []
        for idx, raw_ex in enumerate(payload.exercises):
            try:
                parsed = ExerciseUnionAdapter.validate_python(raw_ex)
                if parsed.exercise_id in seen_ids:
                    validation_errors.append(
                        f"Ejercicio #{idx + 1}: exercise_id duplicado "
                        f"'{parsed.exercise_id}'."
                    )
                    continue
                seen_ids.add(parsed.exercise_id)
                validated_exercises.append(parsed.model_dump(mode="json"))
            except ValidationError as exc:
                for err in exc.errors():
                    loc = ".".join(str(part) for part in err["loc"])
                    validation_errors.append(
                        f"Ejercicio #{idx + 1} ({loc}): {err['msg']}"
                    )

        if validation_errors:
            raise BadRequestError(
                message=(
                    "Uno o más ejercicios contienen errores de validación: "
                    f"{validation_errors[0]}"
                ),
                error_code="HOMEWORK_EXERCISE_VALIDATION_FAILED",
                details={"validation_errors": validation_errors},
            )

        pack.exercises_json = validated_exercises
        if payload.pack_title is not None:
            pack.pack_title = payload.pack_title.strip()
        if payload.estimated_minutes is not None:
            pack.estimated_minutes = payload.estimated_minutes
        if pack.status in (HomeworkPackStatus.PENDING, HomeworkPackStatus.FAILED):
            pack.status = HomeworkPackStatus.READY
            pack.error_message = None

        updated_ids: list[uuid.UUID] = [pack.id]
        skipped_started_ids: list[uuid.UUID] = []

        if payload.apply_to_matching_band and pack.weekly_log_id is not None:
            siblings_stmt = select(HomeworkPack).where(
                HomeworkPack.weekly_log_id == pack.weekly_log_id,
                HomeworkPack.day_index == pack.day_index,
                HomeworkPack.band_snapshot == pack.band_snapshot,
                HomeworkPack.id != pack.id,
            )
            siblings = list((await db.execute(siblings_stmt)).scalars().all())
            sibling_ids = [s.id for s in siblings]
            siblings_with_attempts: set[uuid.UUID] = set()
            if sibling_ids:
                att_stmt = (
                    select(HomeworkAttempt.pack_id)
                    .where(HomeworkAttempt.pack_id.in_(sibling_ids))
                    .distinct()
                )
                siblings_with_attempts = set(
                    (await db.execute(att_stmt)).scalars().all()
                )

            for sibling in siblings:
                if (
                    sibling.status
                    in (HomeworkPackStatus.IN_PROGRESS, HomeworkPackStatus.COMPLETED)
                    or sibling.id in siblings_with_attempts
                ):
                    skipped_started_ids.append(sibling.id)
                    continue
                sibling.exercises_json = [dict(ex) for ex in validated_exercises]
                if payload.pack_title is not None:
                    sibling.pack_title = payload.pack_title.strip()
                if payload.estimated_minutes is not None:
                    sibling.estimated_minutes = payload.estimated_minutes
                if sibling.status in (
                    HomeworkPackStatus.PENDING,
                    HomeworkPackStatus.FAILED,
                ):
                    sibling.status = HomeworkPackStatus.READY
                    sibling.error_message = None
                updated_ids.append(sibling.id)

        await db.commit()
        await db.refresh(pack)

        student = (
            await db.execute(select(User).where(User.id == pack.student_id))
        ).scalar_one()
        attempts_count = int(
            (
                await db.execute(
                    select(func.count(HomeworkAttempt.id)).where(
                        HomeworkAttempt.pack_id == pack.id
                    )
                )
            ).scalar_one()
        )

        return HomeworkPackUpdateResponse(
            pack=TeacherHomeworkPackItemSchema(
                id=pack.id,
                student_id=pack.student_id,
                student_first_name=student.first_name,
                student_full_name=student.full_name,
                weekly_log_id=pack.weekly_log_id,
                course_id=resolved_course_id,
                pack_type=pack.pack_type,
                day_index=pack.day_index,
                target_date=pack.target_date,
                band_snapshot=pack.band_snapshot,
                pack_title=pack.pack_title,
                estimated_minutes=pack.estimated_minutes,
                status=pack.status,
                completed_at=pack.completed_at,
                prompt_version=pack.prompt_version,
                model_used=pack.model_used,
                exercises_json=list(pack.exercises_json or []),
                attempts_count=attempts_count,
                updated_at=pack.updated_at,
            ),
            updated_pack_ids=updated_ids,
            skipped_started_pack_ids=skipped_started_ids,
        )

    @classmethod
    async def list_alerts(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        course_id: uuid.UUID | None = None,
        weekly_log_id: uuid.UUID | None = None,
        include_resolved: bool = False,
    ) -> list[TeacherAlertSchema]:
        """List teacher alerts scoped to ADMIN or assigned TEACHER courses."""
        if course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=course_id, current_user=current_user
            )

        stmt = select(TeacherAlert).options(
            selectinload(TeacherAlert.student),
            selectinload(TeacherAlert.curriculum_item),
        )
        if course_id is not None:
            stmt = stmt.where(TeacherAlert.course_id == course_id)
        else:
            allowed_courses = await cls._list_authorized_course_ids(db, current_user)
            if allowed_courses is not None:
                if not allowed_courses:
                    return []
                stmt = stmt.where(TeacherAlert.course_id.in_(allowed_courses))

        if weekly_log_id is not None:
            stmt = stmt.where(TeacherAlert.weekly_log_id == weekly_log_id)
        if not include_resolved:
            stmt = stmt.where(TeacherAlert.resolved_at.is_(None))

        stmt = stmt.order_by(TeacherAlert.created_at.desc())
        alerts = list((await db.execute(stmt)).scalars().all())
        return [_alert_to_schema(a) for a in alerts]

    @classmethod
    async def resolve_alert(
        cls,
        db: AsyncSession,
        *,
        alert_id: uuid.UUID,
        current_user: User,
    ) -> TeacherAlertSchema:
        """Mark a TeacherAlert as resolved by the authenticated ADMIN/TEACHER."""
        stmt = (
            select(TeacherAlert)
            .where(TeacherAlert.id == alert_id)
            .options(
                selectinload(TeacherAlert.student),
                selectinload(TeacherAlert.curriculum_item),
            )
        )
        alert = (await db.execute(stmt)).scalar_one_or_none()
        if alert is None:
            raise NotFoundError(
                message=f"Alerta con ID '{alert_id}' no encontrada.",
                details={"alert_id": str(alert_id)},
            )
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=alert.course_id, current_user=current_user
        )

        if alert.resolved_at is None:
            alert.resolved_at = datetime.now(UTC)
            alert.resolved_by = current_user.id
            await db.commit()
            await db.refresh(alert)

        return _alert_to_schema(alert)

    @classmethod
    async def list_family_summaries(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        course_id: uuid.UUID | None = None,
        weekly_log_id: uuid.UUID | None = None,
        status: FamilySummaryStatus | None = None,
    ) -> list[WeeklyFamilySummaryTeacherSchema]:
        """List weekly family summaries scoped to authorized courses."""
        if course_id is not None:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=course_id, current_user=current_user
            )

        stmt = (
            select(WeeklyFamilySummary)
            .join(
                WeeklyClassLog,
                WeeklyFamilySummary.weekly_log_id == WeeklyClassLog.id,
            )
            .options(
                selectinload(WeeklyFamilySummary.student),
                selectinload(WeeklyFamilySummary.weekly_log),
            )
        )
        if course_id is not None:
            stmt = stmt.where(WeeklyClassLog.course_id == course_id)
        else:
            allowed_courses = await cls._list_authorized_course_ids(db, current_user)
            if allowed_courses is not None:
                if not allowed_courses:
                    return []
                stmt = stmt.where(WeeklyClassLog.course_id.in_(allowed_courses))

        if weekly_log_id is not None:
            stmt = stmt.where(WeeklyFamilySummary.weekly_log_id == weekly_log_id)
        if status is not None:
            stmt = stmt.where(WeeklyFamilySummary.status == status)

        stmt = stmt.order_by(WeeklyFamilySummary.created_at.desc())
        rows = list((await db.execute(stmt)).scalars().all())
        student_ids = {r.student_id for r in rows}
        emails_by_student: dict[uuid.UUID, list[str]] = defaultdict(list)
        if student_ids:
            link_stmt = (
                select(ParentStudentLink)
                .where(ParentStudentLink.student_id.in_(student_ids))
                .options(selectinload(ParentStudentLink.parent))
            )
            for lnk in (await db.execute(link_stmt)).scalars().all():
                if (
                    lnk.parent is not None
                    and lnk.parent.is_active
                    and lnk.parent.email
                ):
                    emails_by_student[lnk.student_id].append(lnk.parent.email)
        return [
            _summary_to_teacher_schema(
                r, parent_emails=emails_by_student.get(r.student_id, [])
            )
            for r in rows
        ]

    @classmethod
    async def update_family_summary(
        cls,
        db: AsyncSession,
        *,
        summary_id: uuid.UUID,
        payload: WeeklyFamilySummaryUpdateRequest,
        current_user: User,
    ) -> WeeklyFamilySummaryTeacherSchema:
        """Save teacher edits (preserving immutable summary_json) and/or approve."""
        stmt = (
            select(WeeklyFamilySummary)
            .where(WeeklyFamilySummary.id == summary_id)
            .options(
                selectinload(WeeklyFamilySummary.student),
                selectinload(WeeklyFamilySummary.weekly_log),
            )
        )
        record = (await db.execute(stmt)).scalar_one_or_none()
        if record is None:
            raise NotFoundError(
                message=f"Resumen familiar con ID '{summary_id}' no encontrado.",
                details={"summary_id": str(summary_id)},
            )
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=record.weekly_log.course_id, current_user=current_user
        )

        fields_set = payload.model_fields_set
        if "teacher_edited_json" in fields_set:
            record.teacher_edited_json = (
                payload.teacher_edited_json.model_dump(mode="json")
                if payload.teacher_edited_json is not None
                else None
            )
        if payload.status is not None:
            record.status = FamilySummaryStatus(payload.status)

        await db.commit()
        await db.refresh(record)
        return _summary_to_teacher_schema(record)

    @classmethod
    async def send_family_summary(
        cls,
        db: AsyncSession,
        *,
        summary_id: uuid.UUID,
        payload: WeeklyFamilySummarySendRequest,
        current_user: User,
    ) -> WeeklyFamilySummarySendResponse:
        """Issue shareable /family-report/{token}, dispatch SMTP email, mark sent."""
        stmt = (
            select(WeeklyFamilySummary)
            .where(WeeklyFamilySummary.id == summary_id)
            .options(
                selectinload(WeeklyFamilySummary.student),
                selectinload(WeeklyFamilySummary.weekly_log)
                .selectinload(WeeklyClassLog.course)
                .selectinload(Course.curriculum_profile),
            )
        )
        record = (await db.execute(stmt)).scalar_one_or_none()
        if record is None:
            raise NotFoundError(
                message=f"Resumen familiar con ID '{summary_id}' no encontrado.",
                details={"summary_id": str(summary_id)},
            )
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=record.weekly_log.course_id, current_user=current_user
        )

        # Rotate raw share token on explicit send so teacher receives a valid URL
        raw_share_token = generate_raw_access_token()
        record.share_token_hash = hash_access_token(raw_share_token)
        record.status = FamilySummaryStatus.SENT
        record.sent_at = datetime.now(UTC)

        effective_dict = record.teacher_edited_json or record.summary_json
        level_name = (
            record.weekly_log.course.curriculum_profile.name
            if record.weekly_log.course is not None
            and record.weekly_log.course.curriculum_profile is not None
            else course.level
        )
        week_label = format_spanish_week_label(record.weekly_log.week_start_date)
        report_url = build_family_report_url(raw_share_token)
        whatsapp_text = format_whatsapp_summary_text(
            student_first_name=record.student.first_name,
            level_name=level_name,
            week_label=week_label,
            blocks=effective_dict,
            report_url=report_url,
        )

        link_rows = list(
            (
                await db.execute(
                    select(ParentStudentLink)
                    .where(ParentStudentLink.student_id == record.student_id)
                    .options(selectinload(ParentStudentLink.parent))
                )
            )
            .scalars()
            .all()
        )
        linked_parent_emails = [
            lnk.parent.email
            for lnk in link_rows
            if lnk.parent is not None and lnk.parent.is_active and lnk.parent.email
        ]
        resolved_recipient = (
            payload.recipient_email
            if payload.recipient_email and payload.recipient_email.strip()
            else (linked_parent_emails[0] if linked_parent_emails else None)
        )

        delivery = FamilyEmailSender.send_family_summary_email(
            recipient_email=resolved_recipient,
            student_first_name=record.student.first_name,
            level_name=level_name,
            week_label=week_label,
            blocks=effective_dict,
            report_url=report_url,
        )

        await db.commit()
        await db.refresh(record)
        return WeeklyFamilySummarySendResponse(
            summary=_summary_to_teacher_schema(
                record, parent_emails=linked_parent_emails
            ),
            share_token=raw_share_token,
            share_url=report_url,
            whatsapp_text=whatsapp_text,
            email_sent=delivery.email_sent,
            delivery_channel=delivery.delivery_channel,
            delivery_detail=delivery.detail,
        )

    @classmethod
    async def get_public_family_report(
        cls,
        db: AsyncSession,
        *,
        raw_share_token: str,
    ) -> PublicFamilyReportResponse:
        """Public parent read-only endpoint incrementing open_count & opened_at."""
        if not raw_share_token or not raw_share_token.strip():
            raise NotFoundError(message="Informe familiar no encontrado.")

        token_hash = hash_access_token(raw_share_token)
        stmt = (
            select(WeeklyFamilySummary)
            .where(WeeklyFamilySummary.share_token_hash == token_hash)
            .options(
                selectinload(WeeklyFamilySummary.student),
                selectinload(WeeklyFamilySummary.weekly_log)
                .selectinload(WeeklyClassLog.course)
                .selectinload(Course.curriculum_profile),
            )
        )
        record = (await db.execute(stmt)).scalar_one_or_none()
        if record is None:
            raise NotFoundError(message="Informe familiar no encontrado o inválido.")

        now = datetime.now(UTC)
        if record.opened_at is None:
            record.opened_at = now
        record.open_count += 1
        await db.commit()

        packs = await HomeworkPackRepository.list_for_student_week(
            db,
            weekly_log_id=record.weekly_log_id,
            student_id=record.student_id,
        )
        completed_packs = [
            p for p in packs if p.status == HomeworkPackStatus.COMPLETED
        ]
        days_practiced = len({p.day_index for p in completed_packs})
        total_minutes = sum(p.estimated_minutes for p in completed_packs)
        friday_pack = next(
            (p for p in packs if p.pack_type == HomeworkPackKind.FRIDAY_QUIZ),
            None,
        )
        friday_score: float | None = None
        if friday_pack is not None and friday_pack.quiz_result_json:
            raw_score = friday_pack.quiz_result_json.get("total_score_pct")
            if isinstance(raw_score, (int, float)):
                friday_score = float(raw_score)

        stats = await StudentGamificationRepository.get_by_student_id(
            db, student_id=record.student_id
        )
        course = record.weekly_log.course
        level_name = (
            course.curriculum_profile.name
            if course is not None and course.curriculum_profile is not None
            else (course.level if course is not None else "")
        )
        effective_blocks = FamilySummaryBlocksSchema.model_validate(
            record.teacher_edited_json or record.summary_json
        )

        return PublicFamilyReportResponse(
            student_first_name=record.student.first_name,
            level_name=level_name,
            course_name=course.name if course is not None else "",
            week_label=format_spanish_week_label(record.weekly_log.week_start_date),
            week_start_date=record.weekly_log.week_start_date,
            days_practiced=days_practiced,
            total_minutes=total_minutes,
            current_streak=stats.current_streak if stats is not None else 0,
            friday_quiz_score=friday_score,
            summary=effective_blocks,
            opened_at=record.opened_at,
            open_count=record.open_count,
        )

    @classmethod
    async def issue_student_weekly_link(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        student_id: uuid.UUID,
        weekly_log_id: uuid.UUID | None,
        current_user: User,
    ) -> StudentWeeklyLinkResponse:
        """Issue or rotate a SHA-256 WeeklyAccessToken for an enrolled student."""
        course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )

        if weekly_log_id is not None:
            log = await WeeklyClassLogRepository.get_by_id(db, log_id=weekly_log_id)
            if log is None or log.course_id != course.id:
                raise NotFoundError(
                    message="Parte semanal no encontrado para este curso.",
                    details={
                        "course_id": str(course_id),
                        "weekly_log_id": str(weekly_log_id),
                    },
                )
            if log.status != WeeklyLogStatus.PUBLISHED:
                raise BadRequestError(
                    message=(
                        "Solo se pueden emitir enlaces para partes semanales "
                        "publicados."
                    ),
                    error_code="WEEKLY_LOG_NOT_PUBLISHED",
                )
        else:
            logs = await WeeklyClassLogRepository.list_by_course(
                db, course_id=course.id
            )
            published_log = next(
                (item for item in logs if item.status == WeeklyLogStatus.PUBLISHED),
                None,
            )
            if published_log is None:
                raise NotFoundError(
                    message=(
                        "Este curso aún no tiene un parte semanal publicado "
                        "para generar enlaces."
                    ),
                    details={"course_id": str(course_id)},
                )
            log = published_log

        enrollment = await CourseHomeworkRepository.get_enrollment(
            db, course_id=course.id, student_id=student_id
        )
        if enrollment is None or enrollment.status != EnrollmentStatus.ACTIVE:
            raise NotFoundError(
                message="El alumno no está matriculado activamente en este curso.",
                details={
                    "course_id": str(course_id),
                    "student_id": str(student_id),
                },
            )

        raw_token = generate_raw_access_token()
        token_hash = hash_access_token(raw_token)
        expires_at = compute_token_expiry(log.week_start_date)

        existing = await WeeklyAccessTokenRepository.get_by_log_and_student(
            db, weekly_log_id=log.id, student_id=student_id
        )
        if existing is not None:
            existing.token_hash = token_hash
            existing.expires_at = expires_at
            existing.revoked_at = None
            await db.flush()
        else:
            await WeeklyAccessTokenRepository.create_token(
                db,
                student_id=student_id,
                weekly_log_id=log.id,
                token_hash=token_hash,
                expires_at=expires_at,
            )

        await db.commit()
        base = settings.FRONTEND_PUBLIC_BASE_URL.rstrip("/")
        return StudentWeeklyLinkResponse(
            course_id=course.id,
            student_id=student_id,
            weekly_log_id=log.id,
            token=raw_token,
            share_url=f"{base}/hw/{raw_token}",
            expires_at=expires_at,
        )
