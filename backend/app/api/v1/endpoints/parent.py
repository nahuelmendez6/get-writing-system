"""Authenticated Parent / Family Portal endpoints (/api/v1/parent/*)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.security import require_role
from app.homework.automation_service import format_spanish_week_label
from app.homework.models import (
    FamilySummaryStatus,
    SeasonalHomeworkPlan,
    StudentGamificationStats,
    WeeklyClassLog,
    WeeklyFamilySummary,
    WeeklyLogStatus,
)
from app.homework.monitoring_schemas import FamilySummaryBlocksSchema
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    ParentStudentLink,
    User,
    UserRole,
)
from app.schemas.parent import (
    ParentChildCourseSchema,
    ParentChildSummarySchema,
    ParentFamilySummaryItemSchema,
)

router = APIRouter()
require_parent = require_role(UserRole.PARENT)


async def assert_parent_child_link(
    db: AsyncSession,
    *,
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
) -> User:
    """Verify parent is linked to active student and return the student User."""
    stmt = (
        select(ParentStudentLink)
        .where(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == student_id,
        )
        .options(selectinload(ParentStudentLink.student))
    )
    link = (await db.execute(stmt)).scalar_one_or_none()
    if link is None or link.student is None:
        raise AuthorizationError(
            message="You do not have authorised access to this student.",
            error_code="PARENT_CHILD_FORBIDDEN",
        )
    if not link.student.is_active:
        raise NotFoundError(
            message="The student's account is not active.",
            details={"student_id": str(student_id)},
        )
    return link.student


@router.get(
    "/children",
    response_model=list[ParentChildSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List children linked to the authenticated parent",
    description=(
        "Return linked children, their enrolled courses, school grade, access "
        "code, and effort gamification stats. NEVER exposes learning_band."
    ),
)
async def list_my_children(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_parent: Annotated[User, Depends(require_parent)],
) -> list[ParentChildSummarySchema]:
    """List children linked to the authenticated PARENT."""
    stmt = (
        select(ParentStudentLink)
        .where(ParentStudentLink.parent_id == current_parent.id)
        .options(
            selectinload(ParentStudentLink.student)
            .selectinload(User.enrollments)
            .selectinload(CourseEnrollment.course),
        )
    )
    links = list((await db.execute(stmt)).scalars().all())
    children_links = [
        lnk
        for lnk in links
        if lnk.student is not None and lnk.student.is_active
    ]
    if not children_links:
        return []

    student_ids = [lnk.student_id for lnk in children_links]
    stats_rows = list(
        (
            await db.execute(
                select(StudentGamificationStats).where(
                    StudentGamificationStats.student_id.in_(student_ids)
                )
            )
        )
        .scalars()
        .all()
    )
    stats_by_student = {row.student_id: row for row in stats_rows}

    course_ids = {
        enr.course_id
        for lnk in children_links
        for enr in lnk.student.enrollments
        if enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
    }
    courses_with_published_logs: set[uuid.UUID] = set()
    if course_ids:
        pub_rows = (
            await db.execute(
                select(WeeklyClassLog.course_id)
                .where(
                    WeeklyClassLog.course_id.in_(course_ids),
                    WeeklyClassLog.status == WeeklyLogStatus.PUBLISHED,
                )
                .distinct()
            )
        ).scalars().all()
        courses_with_published_logs = set(pub_rows)

    published_seasonal_profiles: set[uuid.UUID] = set(
        (
            await db.execute(
                select(SeasonalHomeworkPlan.curriculum_profile_id)
                .where(SeasonalHomeworkPlan.is_published.is_(True))
                .distinct()
            )
        )
        .scalars()
        .all()
    )

    result: list[ParentChildSummarySchema] = []
    for lnk in children_links:
        student = lnk.student
        active_enrs = [
            enr
            for enr in student.enrollments
            if enr.course is not None
            and enr.course.is_active
            and enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
        ]
        courses = [
            ParentChildCourseSchema(
                course_id=enr.course.id,
                course_code=enr.course.code,
                course_name=enr.course.name,
                level=enr.course.level,
                academic_period=enr.course.academic_period,
                enrollment_status=enr.status,
            )
            for enr in active_enrs
        ]
        courses.sort(key=lambda c: c.course_code)
        stats = stats_by_student.get(student.id)
        has_homework = any(
            enr.course_id in courses_with_published_logs
            or (enr.summer_profile_id in published_seasonal_profiles)
            or (
                enr.course is not None
                and enr.course.curriculum_profile_id in published_seasonal_profiles
            )
            for enr in active_enrs
        )
        result.append(
            ParentChildSummarySchema(
                student_id=student.id,
                first_name=student.first_name,
                full_name=student.full_name,
                school_grade=student.school_grade,
                student_access_code=student.student_access_code,
                relationship_label=lnk.relationship_label,
                courses=courses,
                current_streak=stats.current_streak if stats else 0,
                longest_streak=stats.longest_streak if stats else 0,
                total_stars=stats.total_stars if stats else 0,
                badges=list(stats.badges_json or []) if stats else [],
                has_active_homework=has_homework,
            )
        )

    result.sort(key=lambda item: item.full_name)
    return result


@router.get(
    "/children/{student_id}/summaries",
    response_model=list[ParentFamilySummaryItemSchema],
    status_code=status.HTTP_200_OK,
    summary="List weekly family summaries for a linked child",
)
async def list_child_family_summaries(
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_parent: Annotated[User, Depends(require_parent)],
) -> list[ParentFamilySummaryItemSchema]:
    """Return approved/sent weekly Spanish summaries for a parent's linked child."""
    await assert_parent_child_link(
        db, parent_id=current_parent.id, student_id=student_id
    )

    stmt = (
        select(WeeklyFamilySummary)
        .where(
            WeeklyFamilySummary.student_id == student_id,
            WeeklyFamilySummary.status.in_(
                (FamilySummaryStatus.APPROVED, FamilySummaryStatus.SENT)
            ),
        )
        .options(
            selectinload(WeeklyFamilySummary.weekly_log).selectinload(
                WeeklyClassLog.course
            )
        )
        .order_by(WeeklyFamilySummary.created_at.desc())
    )
    rows = list((await db.execute(stmt)).scalars().all())
    items: list[ParentFamilySummaryItemSchema] = []
    for rec in rows:
        effective = rec.teacher_edited_json or rec.summary_json
        course: Course | None = rec.weekly_log.course if rec.weekly_log else None
        week_start = rec.weekly_log.week_start_date
        items.append(
            ParentFamilySummaryItemSchema(
                id=rec.id,
                student_id=rec.student_id,
                course_name=course.name if course is not None else "",
                week_start_date=week_start,
                week_label=format_spanish_week_label(week_start),
                summary=FamilySummaryBlocksSchema.model_validate(effective),
                sent_at=rec.sent_at,
                created_at=rec.created_at,
            )
        )
    return items
