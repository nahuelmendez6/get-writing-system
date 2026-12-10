"""Deterministic answer submission, attempt persistence, and gamification (HW-BE-04)."""

from datetime import UTC, date, datetime, time

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
)
from app.homework.exercise_schemas import ExerciseUnion, ExerciseUnionAdapter
from app.homework.friday_quiz_service import FridayQuizService
from app.homework.gamification import GamificationService
from app.homework.grader import ExerciseGraderService
from app.homework.models import (
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    WeeklyLogStatus,
)
from app.homework.pack_service import ensure_utc, hash_access_token
from app.homework.repositories import (
    CourseHomeworkRepository,
    CurriculumRepository,
    HomeworkAttemptRepository,
    HomeworkPackRepository,
    StudentGamificationRepository,
    WeeklyAccessTokenRepository,
)
from app.homework.srs_service import SRSService
from app.homework.student_schemas import (
    BucketSortItemGradeSchema,
    ClozeGapGradeSchema,
    FridayQuizResultSchema,
    HomeworkAnswerResultResponse,
    HomeworkAnswerSubmitRequest,
    StudentGamificationSummarySchema,
)
from app.models.academic import EnrollmentStatus, User


def _find_exercise_in_pack(
    pack: HomeworkPack, exercise_id: str
) -> ExerciseUnion | None:
    for raw_ex in pack.exercises_json or []:
        if raw_ex.get("exercise_id") == exercise_id:
            return ExerciseUnionAdapter.validate_python(raw_ex)
    return None


def _count_finalized_exercises(
    *,
    pack: HomeworkPack,
    attempts: list[HomeworkAttempt],
    max_attempts: int,
) -> int:
    exercise_ids = {
        str(ex.get("exercise_id"))
        for ex in (pack.exercises_json or [])
        if ex.get("exercise_id")
    }
    by_exercise: dict[str, list[HomeworkAttempt]] = {}
    for att in attempts:
        if att.exercise_id in exercise_ids:
            by_exercise.setdefault(att.exercise_id, []).append(att)

    finalized = 0
    for ex_id in exercise_ids:
        ex_attempts = by_exercise.get(ex_id, [])
        if any(a.is_correct for a in ex_attempts) or len(ex_attempts) >= max_attempts:
            finalized += 1
    return finalized


class HomeworkAnswerService:
    """Evaluates student answers deterministically, persists attempts, awards stars."""

    @classmethod
    async def _submit_for_student_and_pack(
        cls,
        db: AsyncSession,
        *,
        student: User,
        pack: HomeworkPack,
        payload: HomeworkAnswerSubmitRequest,
        practice_date: date | None = None,
    ) -> HomeworkAnswerResultResponse:
        if pack.status == HomeworkPackStatus.COMPLETED:
            raise ConflictError(
                message="Este pack de deberes ya ha sido completado.",
                error_code="PACK_ALREADY_COMPLETED",
                details={"pack_id": str(pack.id)},
            )
        if pack.status in (HomeworkPackStatus.PENDING, HomeworkPackStatus.FAILED):
            raise ConflictError(
                message="Este pack de deberes todavía no está listo para responder.",
                error_code="PACK_NOT_READY",
                details={"pack_id": str(pack.id), "status": pack.status.value},
            )

        exercise = _find_exercise_in_pack(pack, payload.exercise_id)
        if exercise is None:
            raise NotFoundError(
                message=(
                    f"Ejercicio '{payload.exercise_id}' no encontrado en el pack."
                ),
                details={
                    "pack_id": str(pack.id),
                    "exercise_id": payload.exercise_id,
                },
            )

        max_attempts = ExerciseGraderService.max_attempts_for_pack(pack.pack_type)
        prior_attempts = await HomeworkAttemptRepository.list_for_exercise(
            db,
            pack_id=pack.id,
            exercise_id=exercise.exercise_id,
        )
        if any(a.is_correct for a in prior_attempts) or len(prior_attempts) >= (
            max_attempts
        ):
            raise ConflictError(
                message="Este ejercicio ya ha sido finalizado en este pack.",
                error_code="EXERCISE_ALREADY_FINALIZED",
                details={
                    "pack_id": str(pack.id),
                    "exercise_id": exercise.exercise_id,
                },
            )

        attempt_number = len(prior_attempts) + 1
        answer_dict = payload.answer.model_dump(exclude_none=True)

        # Resolve profile hint_language (defaults to 'es' for younger/lower levels)
        hint_language = "es"
        if (
            pack.weekly_log is not None
            and pack.weekly_log.course is not None
            and pack.weekly_log.course.curriculum_profile is not None
        ):
            hint_language = pack.weekly_log.course.curriculum_profile.hint_language
        elif (
            pack.course is not None
            and pack.course.curriculum_profile is not None
        ):
            hint_language = pack.course.curriculum_profile.hint_language

        grade = ExerciseGraderService.grade(
            exercise=exercise,
            student_answer=answer_dict,
            pack_type=pack.pack_type,
            attempt_number=attempt_number,
            hint_language=hint_language,
        )
        is_inertia_warning = (
            not grade.is_correct
            and payload.response_time_ms > 0
            and payload.response_time_ms < 2000
        )

        curriculum_item = await CurriculumRepository.get_item_by_code(
            db, exercise.curriculum_item_code
        )
        await HomeworkAttemptRepository.create_attempt(
            db,
            pack_id=pack.id,
            exercise_id=exercise.exercise_id,
            curriculum_item_id=(
                curriculum_item.id if curriculum_item is not None else None
            ),
            student_answer_json=answer_dict,
            is_correct=grade.is_correct,
            attempt_number=attempt_number,
            response_time_ms=payload.response_time_ms,
        )

        all_pack_attempts = await HomeworkAttemptRepository.list_for_pack(
            db, pack_id=pack.id
        )
        total_exercises = len(pack.exercises_json or [])
        completed_exercises = _count_finalized_exercises(
            pack=pack,
            attempts=all_pack_attempts,
            max_attempts=max_attempts,
        )

        exercise_finalized = grade.is_correct or not grade.allow_retry
        pack_completed = total_exercises > 0 and completed_exercises >= total_exercises

        # Update deterministic SRS mastery on finalized exercise outcome (HW-BE-05)
        if exercise_finalized and curriculum_item is not None:
            practiced_timestamp = (
                datetime.combine(practice_date, time(12, 0), tzinfo=UTC)
                if practice_date is not None
                else datetime.now(UTC)
            )
            await SRSService.record_finalized_exercise(
                db,
                student_id=student.id,
                curriculum_item_id=curriculum_item.id,
                is_correct=grade.is_correct,
                attempt_number=attempt_number,
                practiced_at=practiced_timestamp,
            )

        if pack_completed:
            pack.status = HomeworkPackStatus.COMPLETED
            pack.completed_at = datetime.now(UTC)
        elif pack.status == HomeworkPackStatus.READY:
            pack.status = HomeworkPackStatus.IN_PROGRESS

        friday_quiz_result: FridayQuizResultSchema | None = None
        if pack_completed and pack.pack_type == HomeworkPackKind.FRIDAY_QUIZ:
            friday_quiz_result = await FridayQuizService.compute_and_persist_result(
                db,
                student_id=student.id,
                friday_pack=pack,
            )

        full_week_completed = False
        if pack_completed and pack.weekly_log_id is not None:
            week_packs = await HomeworkPackRepository.list_for_student_week(
                db,
                weekly_log_id=pack.weekly_log_id,
                student_id=student.id,
            )
            completed_days = {
                p.day_index
                for p in week_packs
                if p.status == HomeworkPackStatus.COMPLETED or p.id == pack.id
            }
            full_week_completed = completed_days == {1, 2, 3, 4, 5}

        stats = await StudentGamificationRepository.get_or_create(
            db, student_id=student.id
        )
        effective_date = practice_date or datetime.now(UTC).date()
        gamification_delta = GamificationService.apply_attempt_outcome(
            stats,
            is_correct=grade.is_correct,
            attempt_number=attempt_number,
            exercise_finalized=exercise_finalized,
            pack_completed=pack_completed,
            pack_type=pack.pack_type,
            practice_date=effective_date,
            full_week_completed=full_week_completed,
        )

        await db.commit()

        item_schemas = (
            [
                BucketSortItemGradeSchema(
                    text=r.text,
                    selected_bucket=r.selected_bucket,
                    is_correct=r.is_correct,
                    expected_bucket=r.expected_bucket,
                )
                for r in grade.item_results
            ]
            if grade.item_results is not None
            else None
        )
        gap_schemas = (
            [
                ClozeGapGradeSchema(
                    gap_number=g.gap_number,
                    submitted_answer=g.submitted_answer,
                    is_correct=g.is_correct,
                    exceeded_max_words=g.exceeded_max_words,
                    expected_answers=g.expected_answers,
                )
                for g in grade.gap_results
            ]
            if grade.gap_results is not None
            else None
        )

        return HomeworkAnswerResultResponse(
            pack_id=pack.id,
            exercise_id=exercise.exercise_id,
            attempt_number=grade.attempt_number,
            max_attempts=grade.max_attempts,
            is_correct=grade.is_correct,
            allow_retry=grade.allow_retry,
            hint=grade.hint,
            explanation=grade.explanation,
            system_message=grade.system_message,
            is_inertia_warning=is_inertia_warning,
            feedback_message=grade.feedback_message,
            correct_answer=grade.correct_answer,
            item_results=item_schemas,
            gap_results=gap_schemas,
            stars_earned=gamification_delta.stars_earned,
            newly_unlocked_badges=gamification_delta.newly_unlocked_badges,
            pack_status=pack.status,
            pack_completed=pack_completed,
            completed_exercises_count=completed_exercises,
            total_exercises_count=total_exercises,
            gamification=StudentGamificationSummarySchema(
                current_streak=gamification_delta.current_streak,
                longest_streak=gamification_delta.longest_streak,
                total_stars=gamification_delta.total_stars,
                badges=gamification_delta.badges,
            ),
            friday_quiz_result=friday_quiz_result,
        )

    @classmethod
    async def submit_answer_by_token(
        cls,
        db: AsyncSession,
        *,
        raw_token: str,
        payload: HomeworkAnswerSubmitRequest,
        practice_date: date | None = None,
    ) -> HomeworkAnswerResultResponse:
        """Validate WeeklyAccessToken, verify pack ownership, and grade answer."""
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

        pack = await HomeworkPackRepository.get_by_id(db, pack_id=payload.pack_id)
        if (
            pack is None
            or pack.student_id != student.id
            or pack.weekly_log_id != record.weekly_log_id
        ):
            raise NotFoundError(
                message="Pack de deberes no encontrado para esta sesión semanal.",
                details={"pack_id": str(payload.pack_id)},
            )

        await WeeklyAccessTokenRepository.touch_last_used(db, record)
        return await cls._submit_for_student_and_pack(
            db,
            student=student,
            pack=pack,
            payload=payload,
            practice_date=practice_date,
        )

    @classmethod
    async def submit_answer_for_authenticated_student(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        payload: HomeworkAnswerSubmitRequest,
        practice_date: date | None = None,
    ) -> HomeworkAnswerResultResponse:
        """Verify pack belongs to the authenticated STUDENT and grade answer."""
        pack = await HomeworkPackRepository.get_by_id(db, pack_id=payload.pack_id)
        if pack is None or pack.student_id != current_user.id:
            raise NotFoundError(
                message="Pack de deberes no encontrado para este alumno.",
                details={"pack_id": str(payload.pack_id)},
            )

        return await cls._submit_for_student_and_pack(
            db,
            student=current_user,
            pack=pack,
            payload=payload,
            practice_date=practice_date,
        )
