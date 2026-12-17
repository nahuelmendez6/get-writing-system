import json
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.parent import assert_parent_child_link
from app.core.config import settings
from app.core.database import get_db_session
from app.core.exceptions import BadRequestError
from app.core.security import require_role
from app.homework.answer_service import HomeworkAnswerService
from app.homework.dashboard_service import HomeworkDashboardService
from app.homework.ingestion_schemas import (
    CourseCurriculumProfileUpdateRequest,
    CurriculumIngestionDraftUpdateRequest,
    CurriculumIngestionJobDetailSchema,
    CurriculumIngestionJobSummarySchema,
    CurriculumIngestionPublishResponse,
    CurriculumJsonImportRequest,
    CurriculumJsonImportResponse,
    CurriculumProfileEditorResponse,
    CurriculumProfileManualUpdateRequest,
    CurriculumProfileManualUpdateResponse,
)
from app.homework.ingestion_service import (
    CurriculumIngestionService,
    parse_doc_roles_json,
)
from app.homework.models import (
    CurriculumIngestionMode,
    CurriculumProfile,
    FamilySummaryStatus,
    SeasonalPeriodType,
    WeeklyClassLog,
)
from app.homework.reinforcement_service import (
    HomeworkReinforcementService,
    ReinforcementCreateRequest,
    ReinforcementPackSummarySchema,
)
from app.homework.seasonal_service import (
    SeasonalHomeworkService,
    SeasonalPlanSchema,
    SeasonalPlanUpsertRequest,
)
from app.homework.schemas import (
    CourseEnrollmentTeacherSchema,
    CourseGeneratedPacksResponse,
    CourseHomeworkDashboardResponse,
    CourseRosterResponse,
    CurriculumProfileSummarySchema,
    CurriculumProfileTreeSchema,
    HomeworkAnswerResultResponse,
    HomeworkAnswerSubmitRequest,
    HomeworkModuleHealthResponse,
    HomeworkPackUpdateRequest,
    HomeworkPackUpdateResponse,
    LearningBandUpdateRequest,
    PublicFamilyReportResponse,
    StudentHomeworkSessionResponse,
    StudentMirrorViewResponse,
    StudentWeeklyLinkResponse,
    TeacherAlertSchema,
    WeeklyClassLogCreateRequest,
    WeeklyClassLogPublishRequest,
    WeeklyClassLogPublishResponse,
    WeeklyClassLogSchema,
    WeeklyClassLogUpdateRequest,
    WeeklyFamilySummarySendRequest,
    WeeklyFamilySummarySendResponse,
    WeeklyFamilySummaryTeacherSchema,
    WeeklyFamilySummaryUpdateRequest,
)
from app.homework.seeds.schema import (
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
)
from app.homework.services import HomeworkCurriculumService
from app.homework.session_service import HomeworkSessionService
from app.models.academic import CourseEnrollment, User, UserRole

router = APIRouter()

require_admin = require_role(UserRole.SUPERADMIN, UserRole.ADMIN)
require_teacher_or_admin = require_role(
    UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER
)
require_student = require_role(UserRole.STUDENT)
require_parent = require_role(UserRole.PARENT)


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


@router.patch(
    "/courses/{course_id}/curriculum-profile",
    status_code=status.HTTP_200_OK,
    summary="Assign or unlink a curriculum profile on a course (ADMIN or assigned TEACHER)",
    description=(
        "Link or unlink a CurriculumProfile for a course. Allowed for ADMIN, "
        "SUPERADMIN, and TEACHER users assigned to the course."
    ),
)
async def assign_course_curriculum_profile(
    course_id: uuid.UUID,
    payload: CourseCurriculumProfileUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> dict[str, str | None]:
    """Link or unlink a CurriculumProfile on a course."""
    course = await HomeworkCurriculumService.assign_course_curriculum_profile(
        db,
        course_id=course_id,
        curriculum_profile_id=payload.curriculum_profile_id,
        current_user=current_user,
    )
    return {
        "course_id": str(course.id),
        "curriculum_profile_id": (
            str(course.curriculum_profile_id)
            if course.curriculum_profile_id is not None
            else None
        ),
    }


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
    summary="Publish weekly class log (full week or specific days)",
    description=(
        "Validate selected curriculum items, publish either the full week (1..5 "
        "when body is omitted or day_indices is null) or specific weekday(s) "
        "(1=Mon..5=Fri), record published_at in UTC, and invoke the Celery "
        "pack-generation hook."
    ),
)
async def publish_weekly_log(
    log_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    payload: WeeklyClassLogPublishRequest | None = None,
) -> WeeklyClassLogPublishResponse:
    """Publish a WeeklyClassLog (full week or specific days) and trigger Celery."""
    return await HomeworkCurriculumService.publish_weekly_log(
        db,
        log_id=log_id,
        current_user=current_user,
        day_indices=payload.day_indices if payload is not None else None,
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


@router.get(
    "/parent/children/{student_id}/session",
    response_model=StudentHomeworkSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Load a linked child's homework session from the Parent Portal",
    description=(
        "Allows an authenticated PARENT to open their linked child's active "
        "homework session directly (especially for younger primary students). "
        "Strips all solutions and never exposes learning_band."
    ),
)
async def get_child_homework_session_for_parent(
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_parent: Annotated[User, Depends(require_parent)],
    day_index: Annotated[
        int | None,
        Query(
            ge=1,
            le=5,
            description="Optional Monday-Friday day index override (1..5)",
        ),
    ] = None,
) -> StudentHomeworkSessionResponse:
    """Resolve a linked child's homework session for an authenticated PARENT."""
    child = await assert_parent_child_link(
        db, parent_id=current_parent.id, student_id=student_id
    )
    return await HomeworkSessionService.get_session_for_authenticated_student(
        db,
        current_user=child,
        day_index=day_index,
    )


@router.post(
    "/parent/children/{student_id}/answer",
    response_model=HomeworkAnswerResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit a linked child's exercise answer from the Parent Portal",
)
async def submit_child_homework_answer_for_parent(
    student_id: uuid.UUID,
    payload: HomeworkAnswerSubmitRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_parent: Annotated[User, Depends(require_parent)],
) -> HomeworkAnswerResultResponse:
    """Deterministically grade a linked child's answer initiated from Parent Portal."""
    child = await assert_parent_child_link(
        db, parent_id=current_parent.id, student_id=student_id
    )
    return await HomeworkAnswerService.submit_answer_for_authenticated_student(
        db,
        current_user=child,
        payload=payload,
    )


@router.get(
    "/courses/{course_id}/dashboard",
    response_model=CourseHomeworkDashboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Get teacher weekly course homework dashboard",
    description=(
        "Return the student x Mon-Fri progress matrix, Friday Mini-Quiz scores, "
        "private learning bands, and course alerts for a weekly log. Restricted "
        "to ADMIN and assigned TEACHER."
    ),
)
async def get_course_homework_dashboard(
    course_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    weekly_log_id: Annotated[
        uuid.UUID | None,
        Query(description="Optional WeeklyClassLog UUID (defaults to latest week)"),
    ] = None,
) -> CourseHomeworkDashboardResponse:
    """Return private teacher weekly course homework matrix and alerts."""
    return await HomeworkDashboardService.get_course_dashboard(
        db,
        course_id=course_id,
        weekly_log_id=weekly_log_id,
        current_user=current_user,
    )


@router.get(
    "/courses/{course_id}/students/{student_id}/mirror",
    response_model=StudentMirrorViewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get teacher Mirror View for a student",
    description=(
        "Return complete generated packs (including hints and solutions), every "
        "student attempt (1 & 2), and the student's SRS mastery table. Strictly "
        "restricted to ADMIN and assigned TEACHER."
    ),
)
async def get_student_homework_mirror(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    weekly_log_id: Annotated[
        uuid.UUID | None,
        Query(description="Optional WeeklyClassLog UUID (defaults to latest week)"),
    ] = None,
) -> StudentMirrorViewResponse:
    """Return full teacher Mirror View for an enrolled student."""
    return await HomeworkDashboardService.get_student_mirror(
        db,
        course_id=course_id,
        student_id=student_id,
        weekly_log_id=weekly_log_id,
        current_user=current_user,
    )


@router.post(
    "/courses/{course_id}/students/{student_id}/weekly-link",
    response_model=StudentWeeklyLinkResponse,
    status_code=status.HTTP_200_OK,
    summary="Issue or rotate real weekly access link for a student",
    description=(
        "Generate or rotate a high-entropy WeeklyAccessToken for an enrolled "
        "student on the active published WeeklyClassLog, storing only its "
        "SHA-256 digest in PostgreSQL. Restricted to ADMIN and assigned TEACHER."
    ),
)
async def issue_student_weekly_link(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    weekly_log_id: Annotated[
        uuid.UUID | None,
        Query(
            description=(
                "Optional published WeeklyClassLog UUID (defaults to latest published)"
            )
        ),
    ] = None,
) -> StudentWeeklyLinkResponse:
    """Issue or rotate a zero-PII /hw/{token} weekly link for a course student."""
    return await HomeworkDashboardService.issue_student_weekly_link(
        db,
        course_id=course_id,
        student_id=student_id,
        weekly_log_id=weekly_log_id,
        current_user=current_user,
    )


@router.post(
    "/courses/{course_id}/students/{student_id}/reinforcements",
    response_model=ReinforcementPackSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Send targeted reinforcement exercises to an individual student",
    description=(
        "Generate and assign a personalized 1-8 exercise reinforcement pack for "
        "a single student based on specific curriculum items. Strictly ADMIN "
        "and assigned TEACHER only."
    ),
)
async def create_student_reinforcement(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    payload: ReinforcementCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> ReinforcementPackSummarySchema:
    """Create and assign an individual reinforcement pack to a course student."""
    return await HomeworkReinforcementService.create_reinforcement_for_student(
        db,
        course_id=course_id,
        student_id=student_id,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/courses/{course_id}/students/{student_id}/reinforcements",
    response_model=list[ReinforcementPackSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List individual reinforcement packs sent to a student",
)
async def list_student_reinforcements(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> list[ReinforcementPackSummarySchema]:
    """List targeted reinforcement packs assigned to a student in a course."""
    return await HomeworkReinforcementService.list_student_reinforcements(
        db,
        course_id=course_id,
        student_id=student_id,
        current_user=current_user,
    )


@router.post(
    "/seasonal-plans",
    response_model=SeasonalPlanSchema,
    status_code=status.HTTP_200_OK,
    summary="Create or publish a Christmas, Easter, or Summer Review homework plan",
)
async def upsert_seasonal_plan(
    payload: SeasonalPlanUpsertRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> SeasonalPlanSchema:
    """Create or update a festivity (Christmas/Easter) or Summer Review plan."""
    return await SeasonalHomeworkService.upsert_plan(
        db, payload=payload, current_user=current_user
    )


@router.get(
    "/seasonal-plans",
    response_model=list[SeasonalPlanSchema],
    status_code=status.HTTP_200_OK,
    summary="List seasonal (Christmas, Easter, Summer) homework plans",
)
async def list_seasonal_plans(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    course_id: Annotated[uuid.UUID | None, Query()] = None,
    curriculum_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    period_type: Annotated[SeasonalPeriodType | None, Query()] = None,
) -> list[SeasonalPlanSchema]:
    """List seasonal plans for a course or curriculum profile."""
    return await SeasonalHomeworkService.list_plans(
        db,
        current_user=current_user,
        course_id=course_id,
        curriculum_profile_id=curriculum_profile_id,
        period_type=period_type,
    )


@router.get(
    "/courses/{course_id}/packs",
    response_model=CourseGeneratedPacksResponse,
    status_code=status.HTTP_200_OK,
    summary="List generated homework packs and exercises for a course week",
    description=(
        "Return all generated HomeworkPacks (including full exercises, answer keys, "
        "hints, and explanations) for a course week so ADMIN or assigned TEACHER "
        "can inspect and edit them."
    ),
)
async def list_course_generated_packs(
    course_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    weekly_log_id: Annotated[uuid.UUID | None, Query()] = None,
    day_index: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> CourseGeneratedPacksResponse:
    """List generated HomeworkPacks for a course week."""
    return await HomeworkDashboardService.list_course_generated_packs(
        db,
        course_id=course_id,
        weekly_log_id=weekly_log_id,
        day_index=day_index,
        current_user=current_user,
    )


@router.patch(
    "/packs/{pack_id}",
    response_model=HomeworkPackUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Edit generated exercises on a HomeworkPack",
    description=(
        "Validate updated exercises strictly against the 7 closed archetypes and "
        "persist teacher edits to a non-completed HomeworkPack. Optionally propagates "
        "changes to unstarted sibling packs in the same day and learning band."
    ),
)
async def update_homework_pack(
    pack_id: uuid.UUID,
    payload: HomeworkPackUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> HomeworkPackUpdateResponse:
    """Update a generated HomeworkPack's title, estimated time, and exercises."""
    return await HomeworkDashboardService.update_homework_pack(
        db,
        pack_id=pack_id,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/alerts",
    response_model=list[TeacherAlertSchema],
    status_code=status.HTTP_200_OK,
    summary="List teacher homework alerts",
    description=(
        "List active (or all) individual and group pedagogical alerts scoped to "
        "ADMIN or the authenticated TEACHER's assigned courses."
    ),
)
async def list_homework_alerts(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    course_id: Annotated[uuid.UUID | None, Query()] = None,
    weekly_log_id: Annotated[uuid.UUID | None, Query()] = None,
    include_resolved: Annotated[bool, Query()] = False,
) -> list[TeacherAlertSchema]:
    """List teacher alerts filtered by course, weekly_log, and resolution state."""
    return await HomeworkDashboardService.list_alerts(
        db,
        current_user=current_user,
        course_id=course_id,
        weekly_log_id=weekly_log_id,
        include_resolved=include_resolved,
    )


@router.patch(
    "/alerts/{alert_id}/resolve",
    response_model=TeacherAlertSchema,
    status_code=status.HTTP_200_OK,
    summary="Resolve a teacher homework alert",
    description="Mark a teacher alert as seen/resolved with UTC timestamp and user.",
)
async def resolve_homework_alert(
    alert_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> TeacherAlertSchema:
    """Mark an alert resolved by an authorized ADMIN or assigned TEACHER."""
    return await HomeworkDashboardService.resolve_alert(
        db,
        alert_id=alert_id,
        current_user=current_user,
    )


@router.get(
    "/family-summaries",
    response_model=list[WeeklyFamilySummaryTeacherSchema],
    status_code=status.HTTP_200_OK,
    summary="List weekly Spanish family summaries",
    description=(
        "List generated WeeklyFamilySummary entries (draft, approved, sent) "
        "scoped to authorized courses."
    ),
)
async def list_family_summaries(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    course_id: Annotated[uuid.UUID | None, Query()] = None,
    weekly_log_id: Annotated[uuid.UUID | None, Query()] = None,
    summary_status: Annotated[
        FamilySummaryStatus | None,
        Query(alias="status"),
    ] = None,
) -> list[WeeklyFamilySummaryTeacherSchema]:
    """List weekly family summaries for teacher review and delivery."""
    return await HomeworkDashboardService.list_family_summaries(
        db,
        current_user=current_user,
        course_id=course_id,
        weekly_log_id=weekly_log_id,
        status=summary_status,
    )


@router.patch(
    "/family-summaries/{summary_id}",
    response_model=WeeklyFamilySummaryTeacherSchema,
    status_code=status.HTTP_200_OK,
    summary="Edit or approve a weekly family summary",
    description=(
        "Persist teacher edits into teacher_edited_json and/or approve the summary "
        "while preserving the original AI summary_json strictly immutable."
    ),
)
async def update_family_summary(
    summary_id: uuid.UUID,
    payload: WeeklyFamilySummaryUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> WeeklyFamilySummaryTeacherSchema:
    """Update teacher_edited_json or approve a WeeklyFamilySummary."""
    return await HomeworkDashboardService.update_family_summary(
        db,
        summary_id=summary_id,
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/family-summaries/{summary_id}/send",
    response_model=WeeklyFamilySummarySendResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a weekly family summary via SMTP and generate public link",
    description=(
        "Mark summary as sent, issue a zero-PII /family-report/{share_token} "
        "link, dispatch email via SMTP when configured, and return WhatsApp text."
    ),
)
async def send_family_summary(
    summary_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    payload: WeeklyFamilySummarySendRequest | None = None,
) -> WeeklyFamilySummarySendResponse:
    """Send a weekly family summary and return shareable link + WhatsApp text."""
    return await HomeworkDashboardService.send_family_summary(
        db,
        summary_id=summary_id,
        payload=payload or WeeklyFamilySummarySendRequest(),
        current_user=current_user,
    )


@router.get(
    "/family-report/{share_token}",
    response_model=PublicFamilyReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Public read-only weekly family report for parents",
    description=(
        "Resolve a zero-PII parent share token, increment open_count, record "
        "opened_at on first access, and return the 4 Spanish summary blocks. "
        "NEVER exposes learning_band, surnames, or email addresses."
    ),
)
async def get_public_family_report(
    share_token: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicFamilyReportResponse:
    """Public mobile-friendly parent report endpoint."""
    return await HomeworkDashboardService.get_public_family_report(
        db,
        raw_share_token=share_token,
    )


# ---------------------------------------------------------------------------
# Staff (ADMIN & TEACHER) Curriculum Ingestion, Manual Edit, Import & Export
# ---------------------------------------------------------------------------


@router.post(
    "/curriculum/ingest",
    response_model=CurriculumIngestionJobDetailSchema,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload academy curriculum documents for asynchronous AI ingestion",
    description=(
        "Accepts multipart/form-data containing 1-10 PDF/DOCX/TXT/MD files and "
        "profile metadata JSON. Stages temporary files, enqueues Celery processing "
        "(purging temporary files in finally), and returns 202 Accepted with job_id. "
        "Available to ADMIN, SUPERADMIN, and TEACHER roles."
    ),
)
async def create_curriculum_ingestion_job(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    files: Annotated[list[UploadFile], File(description="1-10 curriculum documents")],
    profile_metadata: Annotated[
        str,
        Form(description="JSON string conforming to CurriculumProfileSeedSchema"),
    ],
    doc_roles: Annotated[
        str | None,
        Form(description="Optional JSON list or filename->role map"),
    ] = None,
    mode: Annotated[
        CurriculumIngestionMode | None,
        Form(description="Optional explicit mode: create | update"),
    ] = None,
    additional_instructions: Annotated[
        str | None,
        Form(description="Optional coordinator instructions"),
    ] = None,
    use_mock: Annotated[
        bool,
        Form(description="Optional deterministic offline mock mode"),
    ] = False,
    course_id: Annotated[
        uuid.UUID | None,
        Form(
            description=(
                "Optional Course UUID to automatically link to the curriculum "
                "profile when this job is published"
            )
        ),
    ] = None,
) -> CurriculumIngestionJobDetailSchema:
    """Create and enqueue an asynchronous AI curriculum ingestion job (ADMIN/TEACHER)."""
    try:
        raw_meta = json.loads(profile_metadata)
        profile_schema = CurriculumProfileSeedSchema.model_validate(raw_meta)
    except json.JSONDecodeError as exc:
        raise BadRequestError(
            f"El campo 'profile_metadata' no es JSON válido: {exc}"
        ) from exc
    except ValidationError as exc:
        raise BadRequestError(
            "Los metadatos del perfil curricular no son válidos.",
            details={
                "errors": [
                    f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}"
                    for e in exc.errors()
                ]
            },
        ) from exc

    filenames = [f.filename or f"document_{i}.txt" for i, f in enumerate(files)]
    roles = parse_doc_roles_json(doc_roles, filenames)

    files_payload = []
    for upload, name, role in zip(files, filenames, roles, strict=True):
        content = await upload.read()
        files_payload.append((name, content, role))

    return await CurriculumIngestionService.create_ingestion_job(
        db,
        current_user=current_user,
        files_payload=files_payload,
        profile_meta=profile_schema,
        mode=mode,
        additional_instructions=additional_instructions,
        use_mock=use_mock,
        course_id=course_id,
    )


@router.get(
    "/curriculum/ingest",
    response_model=list[CurriculumIngestionJobSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List recent curriculum ingestion jobs",
    description=(
        "List recent curriculum ingestion jobs ordered newest first (ADMIN/TEACHER)."
    ),
)
async def list_curriculum_ingestion_jobs(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    course_id: Annotated[
        uuid.UUID | None,
        Query(description="Optional course UUID to filter related ingestion jobs"),
    ] = None,
) -> list[CurriculumIngestionJobSummarySchema]:
    """Return recent curriculum ingestion jobs."""
    return await CurriculumIngestionService.list_jobs(
        db, limit=limit, course_id=course_id, current_user=current_user
    )


@router.get(
    "/curriculum/ingest/{job_id}",
    response_model=CurriculumIngestionJobDetailSchema,
    status_code=status.HTTP_200_OK,
    summary="Get curriculum ingestion job status, draft JSON, warnings and DB diff",
    description=(
        "Return full job detail including editable draft_json, extraction_summary, "
        "warnings, validation_errors, and live diff preview against DB (ADMIN/TEACHER)."
    ),
)
async def get_curriculum_ingestion_job(
    job_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumIngestionJobDetailSchema:
    """Fetch a single CurriculumIngestionJob with live diff preview."""
    return await CurriculumIngestionService.get_job_detail(db, job_id=job_id)


@router.patch(
    "/curriculum/ingest/{job_id}",
    response_model=CurriculumIngestionJobDetailSchema,
    status_code=status.HTTP_200_OK,
    summary="Save and live-validate edited curriculum ingestion draft",
    description=(
        "Persist staff edits to draft_json, re-validate against "
        "CurriculumSeedSchema, and return updated diff preview (ADMIN/TEACHER)."
    ),
)
async def update_curriculum_ingestion_draft(
    job_id: uuid.UUID,
    payload: CurriculumIngestionDraftUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumIngestionJobDetailSchema:
    """Update draft_json and live-validate against CurriculumSeedSchema."""
    return await CurriculumIngestionService.update_draft_and_validate(
        db,
        job_id=job_id,
        draft_json=payload.draft_json,
    )


@router.post(
    "/curriculum/ingest/{job_id}/publish",
    response_model=CurriculumIngestionPublishResponse,
    status_code=status.HTTP_200_OK,
    summary="Publish validated curriculum draft to database via idempotent loader",
    description=(
        "Validate draft_json strictly with CurriculumSeedSchema and upsert into DB "
        "using load_curriculum_seed() (never deletes existing units/items, preserves "
        "UUIDs, increments version only on real changes). Available to ADMIN & TEACHER."
    ),
)
async def publish_curriculum_ingestion_job(
    job_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
    course_id: Annotated[
        uuid.UUID | None,
        Query(
            description=(
                "Optional Course UUID to link to the published CurriculumProfile "
                "(overrides any target_course_id stored on the job)."
            )
        ),
    ] = None,
) -> CurriculumIngestionPublishResponse:
    """Publish a validated curriculum ingestion draft into the database."""
    return await CurriculumIngestionService.publish_ingestion_job(
        db, job_id=job_id, course_id=course_id, current_user=current_user
    )


@router.post(
    "/curriculum/import-json",
    response_model=CurriculumJsonImportResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate (dry_run) or directly import a CurriculumSeedSchema JSON",
    description=(
        "Fast-path technical JSON import supporting dry_run=true preview diff and "
        "dry_run=false idempotent upsert via load_curriculum_seed(). ADMIN/TEACHER."
    ),
)
async def import_curriculum_json(
    payload: CurriculumJsonImportRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumJsonImportResponse:
    """Validate or upsert a CurriculumSeedSchema JSON payload."""
    return await CurriculumIngestionService.import_seed_json(
        db,
        raw_json=payload.seed_json,
        dry_run=payload.dry_run,
        course_id=payload.course_id,
        current_user=current_user,
    )


@router.get(
    "/curriculum/profiles/{profile_id}/export-json",
    response_model=CurriculumSeedSchema,
    status_code=status.HTTP_200_OK,
    summary="Export a persisted curriculum profile as CurriculumSeedSchema JSON",
    description=(
        "Serialize a database CurriculumProfile and all its units/items back to "
        "CurriculumSeedSchema v1.0 JSON for Git synchronization (ADMIN/TEACHER)."
    ),
)
async def export_curriculum_profile_json(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumSeedSchema:
    """Export a curriculum profile tree as a strict CurriculumSeedSchema JSON."""
    return await CurriculumIngestionService.export_profile_as_seed_schema(
        db,
        profile_id=profile_id,
    )


@router.get(
    "/curriculum/profiles/{profile_id}/editor",
    response_model=CurriculumProfileEditorResponse,
    status_code=status.HTTP_200_OK,
    summary="Load a published curriculum profile for manual editing",
    description=(
        "Return the published CurriculumProfile serialized as CurriculumSeedSchema "
        "along with lists of unit/item codes currently referenced in weekly logs or "
        "student activity (editable, but protected against deletion). ADMIN/TEACHER."
    ),
)
async def get_curriculum_profile_for_edit(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumProfileEditorResponse:
    """Load an already-published curriculum profile for manual editing."""
    return await CurriculumIngestionService.get_profile_for_manual_edit(
        db,
        profile_id=profile_id,
    )


@router.put(
    "/curriculum/profiles/{profile_id}",
    response_model=CurriculumProfileManualUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Save manual edits to an already-published curriculum profile",
    description=(
        "Manually update profile metadata, units, and items of a published "
        "curriculum. Preserves existing UUIDs, increments item version on changes, "
        "and safely deletes removed units/items only if unreferenced in history. "
        "Available to ADMIN, SUPERADMIN, and TEACHER roles."
    ),
)
async def update_curriculum_profile_manually(
    profile_id: uuid.UUID,
    payload: CurriculumProfileManualUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CurriculumProfileManualUpdateResponse:
    """Persist manual edits to an already-published curriculum profile."""
    return await CurriculumIngestionService.update_published_profile_manually(
        db,
        profile_id=profile_id,
        raw_json=payload.seed_json,
        delete_removed=payload.delete_removed,
    )
