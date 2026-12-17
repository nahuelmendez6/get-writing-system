"""Student homework session resolution for magic links and JWT students (HW-BE-03)."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, NotFoundError
from app.homework.ai_client import HomeworkAIClientProtocol
from app.homework.models import (
    HomeworkPack,
    HomeworkPackKind,
    WeeklyClassLog,
    WeeklyLogStatus,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    compute_day_index_for_date,
    ensure_utc,
    hash_access_token,
)
from app.homework.repositories import (
    CourseHomeworkRepository,
    HomeworkPackRepository,
    StudentGamificationRepository,
    WeeklyAccessTokenRepository,
    WeeklyClassLogRepository,
)
from app.homework.seasonal_service import SeasonalHomeworkService
from app.homework.student_schemas import (
    StudentGamificationSummarySchema,
    StudentHomeworkSessionResponse,
    WeeklyDayProgressSchema,
    sanitize_pack_for_student,
)
from app.models.academic import Course, EnrollmentStatus, LearningBand, User


def _build_weekly_progress(
    *,
    week_start_date: date,
    packs_by_day: dict[int, HomeworkPack],
    published_days: set[int] | None = None,
) -> list[WeeklyDayProgressSchema]:
    progress: list[WeeklyDayProgressSchema] = []
    for day_idx in range(1, 6):
        pack = packs_by_day.get(day_idx)
        target_dt = week_start_date + timedelta(days=day_idx - 1)
        default_kind = (
            HomeworkPackKind.FRIDAY_QUIZ if day_idx == 5 else HomeworkPackKind.DAILY
        )
        if pack is not None:
            progress.append(
                WeeklyDayProgressSchema(
                    day_index=day_idx,
                    target_date=pack.target_date,
                    pack_type=pack.pack_type,
                    status=pack.status,
                    completed_at=pack.completed_at,
                )
            )
        elif published_days is not None and day_idx not in published_days:
            progress.append(
                WeeklyDayProgressSchema(
                    day_index=day_idx,
                    target_date=target_dt,
                    pack_type=default_kind,
                    status="not_published",
                    completed_at=None,
                )
            )
        else:
            progress.append(
                WeeklyDayProgressSchema(
                    day_index=day_idx,
                    target_date=target_dt,
                    pack_type=default_kind,
                    status="not_generated",
                    completed_at=None,
                )
            )
    return progress


class HomeworkSessionService:
    """Loads student homework sessions via weekly access token or student JWT."""

    @staticmethod
    async def _assemble_session(
        db: AsyncSession,
        *,
        student: User,
        weekly_log: WeeklyClassLog,
        course: Course,
        learning_band: LearningBand,
        day_index: int | None = None,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> StudentHomeworkSessionResponse:
        published_days_list = weekly_log.published_days
        published_days_set = set(published_days_list)

        if day_index is not None:
            active_day = max(1, min(day_index, 5))
        else:
            today_day = compute_day_index_for_date(weekly_log.week_start_date)
            if today_day in published_days_set:
                active_day = today_day
            else:
                prior_published = [d for d in published_days_list if d <= today_day]
                if prior_published:
                    active_day = prior_published[-1]
                elif published_days_list:
                    active_day = published_days_list[0]
                else:
                    active_day = today_day

        # Controlled fallback: only ensure pack if active_day has been published
        active_pack: HomeworkPack | None = None
        if active_day in published_days_set:
            active_pack = (
                await HomeworkPackGenerationService.ensure_day_pack_for_student(
                    db,
                    weekly_log=weekly_log,
                    course=course,
                    student_id=student.id,
                    learning_band=learning_band,
                    day_index=active_day,
                    ai_client=ai_client,
                )
            )

        week_packs = await HomeworkPackRepository.list_for_student_week(
            db,
            weekly_log_id=weekly_log.id,
            student_id=student.id,
        )
        packs_by_day = {pack.day_index: pack for pack in week_packs}
        if active_pack is not None:
            packs_by_day[active_pack.day_index] = active_pack

        profile = course.curriculum_profile
        level_code = profile.code if profile is not None else course.level
        hint_language = (
            profile.hint_language
            if profile is not None and profile.hint_language in ("es", "en", "bilingual")
            else "es"
        )
        age_min = profile.age_min if profile is not None else 8
        age_max = profile.age_max if profile is not None else 10
        session_minutes_target = (
            profile.session_minutes_target if profile is not None else 10
        )

        stats = await StudentGamificationRepository.get_by_student_id(
            db, student_id=student.id
        )
        gamification_summary = (
            StudentGamificationSummarySchema(
                current_streak=stats.current_streak,
                longest_streak=stats.longest_streak,
                total_stars=stats.total_stars,
                badges=list(stats.badges_json or []),
            )
            if stats is not None
            else StudentGamificationSummarySchema()
        )

        reinforcements = await HomeworkPackRepository.list_pending_reinforcements_for_student(
            db, student_id=student.id
        )
        seasonal_packs = await SeasonalHomeworkService.ensure_seasonal_packs_for_student(
            db, student=student, ai_client=ai_client
        )

        return StudentHomeworkSessionResponse(
            student_first_name=student.first_name,
            course_name=course.name,
            level_code=level_code,
            hint_language=hint_language,  # type: ignore[arg-type]
            age_min=age_min,
            age_max=age_max,
            session_minutes_target=session_minutes_target,
            week_start_date=weekly_log.week_start_date,
            active_day_index=active_day,
            weekly_progress=_build_weekly_progress(
                week_start_date=weekly_log.week_start_date,
                packs_by_day=packs_by_day,
                published_days=published_days_set,
            ),
            gamification=gamification_summary,
            active_pack=(
                sanitize_pack_for_student(active_pack)
                if active_pack is not None
                else None
            ),
            reinforcement_packs=[
                sanitize_pack_for_student(r) for r in reinforcements
            ],
            seasonal_packs=[
                sanitize_pack_for_student(s) for s in seasonal_packs
            ],
        )

    @classmethod
    async def get_session_by_token(
        cls,
        db: AsyncSession,
        *,
        raw_token: str,
        day_index: int | None = None,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> StudentHomeworkSessionResponse:
        """Resolve a primary student's homework session from a weekly magic token."""
        if not raw_token or not raw_token.strip():
            raise AuthenticationError(
                message="Enlace semanal inválido.",
                error_code="INVALID_HOMEWORK_TOKEN",
            )

        token_hash = hash_access_token(raw_token)
        record = await WeeklyAccessTokenRepository.get_by_token_hash(db, token_hash)
        if record is None:
            raise AuthenticationError(
                message="Enlace semanal inválido o no encontrado.",
                error_code="INVALID_HOMEWORK_TOKEN",
            )

        now = datetime.now(UTC)
        if record.revoked_at is not None:
            raise AuthenticationError(
                message="Este enlace semanal ha sido revocado.",
                error_code="HOMEWORK_TOKEN_REVOKED",
            )

        if ensure_utc(record.expires_at) <= now:
            raise AuthenticationError(
                message="Este enlace semanal ha expirado.",
                error_code="HOMEWORK_TOKEN_EXPIRED",
            )

        student = record.student
        weekly_log = record.weekly_log
        course = weekly_log.course if weekly_log is not None else None
        if (
            student is None
            or not student.is_active
            or weekly_log is None
            or weekly_log.status != WeeklyLogStatus.PUBLISHED
            or course is None
            or not course.is_active
        ):
            raise AuthenticationError(
                message="Sesión de deberes no disponible para este enlace.",
                error_code="INVALID_HOMEWORK_TOKEN",
            )

        enrollment = await CourseHomeworkRepository.get_enrollment(
            db,
            course_id=course.id,
            student_id=student.id,
        )
        if enrollment is None or enrollment.status != EnrollmentStatus.ACTIVE:
            raise AuthenticationError(
                message="Matrícula inactiva para este enlace semanal.",
                error_code="INVALID_HOMEWORK_TOKEN",
            )

        await WeeklyAccessTokenRepository.touch_last_used(db, record)
        await db.commit()

        return await cls._assemble_session(
            db,
            student=student,
            weekly_log=weekly_log,
            course=course,
            learning_band=enrollment.learning_band,
            day_index=day_index,
            ai_client=ai_client,
        )

    @classmethod
    async def get_session_for_authenticated_student(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        day_index: int | None = None,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> StudentHomeworkSessionResponse:
        """Resolve the active homework session for a JWT-authenticated STUDENT."""
        latest = await WeeklyClassLogRepository.get_latest_published_log_for_student(
            db,
            student_id=current_user.id,
        )
        if latest is None:
            reinforcements = await HomeworkPackRepository.list_pending_reinforcements_for_student(
                db, student_id=current_user.id
            )
            seasonal_packs = await SeasonalHomeworkService.ensure_seasonal_packs_for_student(
                db, student=current_user, ai_client=ai_client
            )
            fallback_packs = [*reinforcements, *seasonal_packs]
            if fallback_packs:
                first = fallback_packs[0]
                course_ref = first.course if hasattr(first, "course") else None
                profile_ref = (
                    course_ref.curriculum_profile
                    if course_ref is not None
                    else None
                )
                stats = await StudentGamificationRepository.get_by_student_id(
                    db, student_id=current_user.id
                )
                gamification_summary = (
                    StudentGamificationSummarySchema(
                        current_streak=stats.current_streak,
                        longest_streak=stats.longest_streak,
                        total_stars=stats.total_stars,
                        badges=list(stats.badges_json or []),
                    )
                    if stats is not None
                    else StudentGamificationSummarySchema()
                )
                today = datetime.now(UTC).date()
                return StudentHomeworkSessionResponse(
                    student_first_name=current_user.first_name,
                    course_name=course_ref.name if course_ref else "Get Idiomas",
                    level_code=profile_ref.code if profile_ref else "GET",
                    hint_language=(
                        profile_ref.hint_language  # type: ignore[arg-type]
                        if profile_ref
                        and profile_ref.hint_language in ("es", "en", "bilingual")
                        else "es"
                    ),
                    age_min=profile_ref.age_min if profile_ref else 8,
                    age_max=profile_ref.age_max if profile_ref else 10,
                    session_minutes_target=(
                        profile_ref.session_minutes_target if profile_ref else 10
                    ),
                    week_start_date=today,
                    active_day_index=1,
                    weekly_progress=[],
                    gamification=gamification_summary,
                    active_pack=sanitize_pack_for_student(first),
                    reinforcement_packs=[
                        sanitize_pack_for_student(r) for r in reinforcements
                    ],
                    seasonal_packs=[
                        sanitize_pack_for_student(s) for s in seasonal_packs
                    ],
                )
            raise NotFoundError(
                message="Aún no tienes deberes semanales publicados.",
                details={"student_id": str(current_user.id)},
            )

        weekly_log, course, enrollment = latest
        return await cls._assemble_session(
            db,
            student=current_user,
            weekly_log=weekly_log,
            course=course,
            learning_band=enrollment.learning_band,
            day_index=day_index,
            ai_client=ai_client,
        )
