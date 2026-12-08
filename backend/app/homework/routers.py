import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.core.security import require_role
from app.homework.answer_service import HomeworkAnswerService
from app.homework.models import CurriculumProfile, WeeklyClassLog
from app.homework.schemas import (
    CourseEnrollmentTeacherSchema,
    CourseRosterResponse,
    CurriculumProfileSummarySchema,
    CurriculumProfileTreeSchema,
    HomeworkAnswerResultResponse,
    HomeworkAnswerSubmitRequest,
    HomeworkModuleHealthResponse,
    LearningBandUpdateRequest,
    StudentHomeworkSessionResponse,
    WeeklyClassLogCreateRequest,
    WeeklyClassLogPublishResponse,
    WeeklyClassLogSchema,
    WeeklyClassLogUpdateRequest,
)
from app.homework.services import HomeworkCurriculumService
from app.homework.session_service import HomeworkSessionService
from app.models.academic import CourseEnrollment, User, UserRole

router = APIRouter()

require_teacher_or_admin = require_role(UserRole.ADMIN, UserRole.TEACHER)
require_student = require_role(UserRole.STUDENT)


@router.get(
    "/health",
    response_model=HomeworkModuleHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Homework module health check",
    description=(
        "Verify that the isolated Homework Agent (Agente 3) module router "
        "is mounted under /api/v1/homework."
    ),
)
async def homework_module_health() -> HomeworkModuleHealthResponse:
    """Return operational status for the Homework Agent module."""
    return HomeworkModuleHealthResponse(
        module="homework",
        status="healthy",
        version=settings.VERSION,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/curriculum/profiles",
    response_model=list[CurriculumProfileSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List curriculum profiles",
    description=(
        "List all available multi-level curriculum profiles (e.g. GET_1..GET_6, "
        "Teens). Restricted to ADMIN and TEACHER roles."
    ),
)
async def list_curriculum_profiles(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> list[CurriculumProfile]:
    """Return all multi-level curriculum profiles ordered by code."""
    return await HomeworkCurriculumService.list_profiles(db)


@router.get(
    "/curriculum/profiles/{profile_id}/tree",
    response_model=CurriculumProfileTreeSchema,
    status_code=status.HTTP_200_OK,
    summary="Get ordered curriculum tree",
    description=(
        "Retrieve the full ordered curriculum tree (units -> items) for a profile. "
        "When course_id is provided, each item is annotated with previous weeks "
        "in which it was covered for that course."
    ),
)
async def get_curriculum_profile_tree(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    course_id: Annotated[
        uuid.UUID | None,
        Query(
            description=(
                "Optional course UUID to annotate items with prior weeks covered"
            )
        ),
    ] = None,
) -> CurriculumProfileTreeSchema:
    """Return an ordered curriculum profile tree with optional course week coverage."""
    return await HomeworkCurriculumService.get_profile_tree_response(
        db,
        profile_id=profile_id,
        current_user=current_user,
        course_id=course_id,
    )


@router.get(
    "/courses/{course_id}/roster",
    response_model=CourseRosterResponse,
    status_code=status.HTTP_200_OK,
    summary="Get private course roster with learning bands",
    description=(
        "List students enrolled in a course along with their private learning_band "
        "(support | core | plus). Strictly restricted to ADMIN and assigned TEACHER."
    ),
)
async def get_course_roster(
    course_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CourseRosterResponse:
    """Return course students and their private learning bands."""
    return await HomeworkCurriculumService.get_course_roster(
        db,
        course_id=course_id,
        current_user=current_user,
    )


@router.patch(
    "/courses/{course_id}/enrollments/{student_id}/band",
    response_model=CourseEnrollmentTeacherSchema,
    status_code=status.HTTP_200_OK,
    summary="Update student's private learning band",
    description=(
        "Update a student's private pedagogical learning_band (support | core | plus) "
        "for a course. Strictly restricted to ADMIN and assigned TEACHER."
    ),
)
async def update_student_learning_band(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    payload: LearningBandUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CourseEnrollment:
    """Update and return an enrollment's private learning_band."""
    return await HomeworkCurriculumService.update_student_learning_band(
        db,
        course_id=course_id,
        student_id=student_id,
        learning_band=payload.learning_band,
        current_user=current_user,
    )


@router.post(
    "/weekly-logs",
    response_model=WeeklyClassLogSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create draft weekly class log",
    description=(
        "Create a new draft WeeklyClassLog for a course and week_start_date. "
        "Returns 409 Conflict if a log already exists for that course and week."
    ),
)
async def create_weekly_log(
    payload: WeeklyClassLogCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> WeeklyClassLog:
    """Create a draft WeeklyClassLog for an authorized course."""
    return await HomeworkCurriculumService.create_weekly_log_for_user(
        db,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/weekly-logs",
    response_model=list[WeeklyClassLogSchema],
    status_code=status.HTTP_200_OK,
    summary="List weekly class logs for a course",
    description=(
        "Return the weekly class log history for a course ordered newest first."
    ),
)
async def list_weekly_logs(
    course_id: Annotated[
        uuid.UUID,
        Query(description="Course UUID to filter weekly class logs"),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> list[WeeklyClassLog]:
    """List weekly class logs for an authorized course."""
    return await HomeworkCurriculumService.list_weekly_logs(
        db,
        course_id=course_id,
        current_user=current_user,
    )


@router.get(
    "/weekly-logs/{log_id}",
    response_model=WeeklyClassLogSchema,
    status_code=status.HTTP_200_OK,
    summary="Get weekly class log detail",
    description=(
        "Retrieve a single WeeklyClassLog by ID after verifying course ownership."
    ),
)
async def get_weekly_log(
    log_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> WeeklyClassLog:
    """Fetch a single WeeklyClassLog for an authorized course."""
    return await HomeworkCurriculumService.get_weekly_log(
        db,
        log_id=log_id,
        current_user=current_user,
    )


@router.patch(
    "/weekly-logs/{log_id}",
    response_model=WeeklyClassLogSchema,
    status_code=status.HTTP_200_OK,
    summary="Update weekly class log items or notes",
    description=(
        "Update curriculum_item_ids and/or teacher_notes on a WeeklyClassLog. "
        "Draft logs may be freely edited; published logs must retain at least 1 item."
    ),
)
async def update_weekly_log(
    log_id: uuid.UUID,
    payload: WeeklyClassLogUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> WeeklyClassLog:
    """Apply draft or controlled updates to a WeeklyClassLog."""
    return await HomeworkCurriculumService.update_weekly_log(
        db,
        log_id=log_id,
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/weekly-logs/{log_id}/publish",
    response_model=WeeklyClassLogPublishResponse,
    status_code=status.HTTP_200_OK,
    summary="Publish weekly class log",
    description=(
        "Validate at least 1 curriculum item is selected, transition status to "
        "published, record published_at in UTC, and invoke the post-publish hook "
        "prepared for Celery dispatch in HW-BE-03."
    ),
)
async def publish_weekly_log(
    log_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> WeeklyClassLogPublishResponse:
    """Publish a draft WeeklyClassLog and trigger the post-publish dispatch hook."""
    return await HomeworkCurriculumService.publish_weekly_log(
        db,
        log_id=log_id,
        current_user=current_user,
    )


@router.get(
    "/session/{token}",
    response_model=StudentHomeworkSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Load student homework session via weekly access token",
    description=(
        "Load a primary student's active homework session using a zero-PII "
        "weekly access token. Strips all exercise solutions and never exposes "
        "learning_band. Triggers controlled fallback generation if the active "
        "day's pack was not pregenerated."
    ),
)
async def get_homework_session_by_token(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    day_index: Annotated[
        int | None,
        Query(
            ge=1,
            le=5,
            description="Optional Monday-Friday day index override (1..5)",
        ),
    ] = None,
) -> StudentHomeworkSessionResponse:
    """Resolve and return a sanitized student homework session for a weekly token."""
    return await HomeworkSessionService.get_session_by_token(
        db,
        raw_token=token,
        day_index=day_index,
    )


@router.get(
    "/my-session",
    response_model=StudentHomeworkSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Load authenticated student's homework session",
    description=(
        "JWT-authenticated equivalent of /session/{token} for older students "
        "(STUDENT role). Strips all exercise solutions and never exposes "
        "learning_band."
    ),
)
async def get_my_homework_session(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_student)],
    day_index: Annotated[
        int | None,
        Query(
            ge=1,
            le=5,
            description="Optional Monday-Friday day index override (1..5)",
        ),
    ] = None,
) -> StudentHomeworkSessionResponse:
    """Resolve and return a sanitized homework session for the logged-in STUDENT."""
    return await HomeworkSessionService.get_session_for_authenticated_student(
        db,
        current_user=current_user,
        day_index=day_index,
    )


@router.post(
    "/session/{token}/answer",
    response_model=HomeworkAnswerResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit and deterministically grade a student exercise answer via token",
    description=(
        "Grade an exercise answer in pure Python (0 LLM calls, < 100 ms) using "
        "a weekly access token. Enforces 2 attempts with hint on daily packs, "
        "1 attempt without hint on Friday Mini-Quiz, persists HomeworkAttempt, "
        "and updates effort-centered streaks, stars, and consistency badges."
    ),
)
async def submit_homework_answer_by_token(
    token: str,
    payload: HomeworkAnswerSubmitRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> HomeworkAnswerResultResponse:
    """Deterministically grade a token-authenticated student's homework answer."""
    return await HomeworkAnswerService.submit_answer_by_token(
        db,
        raw_token=token,
        payload=payload,
    )


@router.post(
    "/my-session/answer",
    response_model=HomeworkAnswerResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit and deterministically grade an authenticated student's answer",
    description=(
        "JWT-authenticated equivalent of /session/{token}/answer for older "
        "students (STUDENT role). Pure-Python deterministic grading with "
        "auditable attempt persistence and gamification updates."
    ),
)
async def submit_my_homework_answer(
    payload: HomeworkAnswerSubmitRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_student)],
) -> HomeworkAnswerResultResponse:
    """Deterministically grade a JWT-authenticated STUDENT's homework answer."""
    return await HomeworkAnswerService.submit_answer_for_authenticated_student(
        db,
        current_user=current_user,
        payload=payload,
    )
