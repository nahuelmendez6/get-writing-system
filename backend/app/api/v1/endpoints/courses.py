"""Academic courses, teacher assignment, and enrollment endpoints."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.core.security import get_current_user, require_role
from app.homework.models import CurriculumProfile
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    ParentStudentLink,
    User,
    UserRole,
)
from app.schemas.courses import (
    CourseCreateRequest,
    CourseEnrollmentCreateRequest,
    CourseEnrollmentUpdateRequest,
    CourseStudentBriefSchema,
    CourseSummarySchema,
    CourseTeacherAssignRequest,
    CourseTeacherBriefSchema,
    CourseUpdateRequest,
)

router = APIRouter()
require_admin = require_role(UserRole.SUPERADMIN, UserRole.ADMIN)
require_teacher_or_admin = require_role(
    UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER
)


def _serialize_course(
    course: Course, *, include_students: bool
) -> CourseSummarySchema:
    teachers = [
        CourseTeacherBriefSchema(
            id=link.teacher.id,
            first_name=link.teacher.first_name,
            full_name=link.teacher.full_name,
            email=link.teacher.email,
        )
        for link in course.teachers
        if link.teacher is not None and link.teacher.is_active
    ]
    teachers.sort(key=lambda t: t.full_name)

    active_enrollments = [
        enr
        for enr in course.enrollments
        if enr.student is not None
        and enr.student.is_active
        and enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
    ]

    students: list[CourseStudentBriefSchema] = []
    if include_students:
        students = [
            CourseStudentBriefSchema(
                id=enr.student.id,
                first_name=enr.student.first_name,
                full_name=enr.student.full_name,
                email=enr.student.email,
                student_access_code=enr.student.student_access_code,
                school_grade=enr.student.school_grade,
                status=enr.status,
                summer_profile_id=enr.summer_profile_id,
            )
            for enr in active_enrollments
        ]
        students.sort(key=lambda s: s.full_name)

    profile = course.curriculum_profile
    return CourseSummarySchema(
        id=course.id,
        code=course.code,
        name=course.name,
        level=course.level,
        academic_period=course.academic_period,
        is_active=course.is_active,
        curriculum_profile_id=course.curriculum_profile_id,
        curriculum_profile_code=profile.code if profile is not None else None,
        curriculum_profile_name=profile.name if profile is not None else None,
        teachers=teachers,
        students=students,
        student_count=len(active_enrollments),
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


async def _load_course_full(
    db: AsyncSession, course_id: uuid.UUID
) -> Course | None:
    stmt = (
        select(Course)
        .where(Course.id == course_id)
        .options(
            selectinload(Course.curriculum_profile),
            selectinload(Course.teachers).selectinload(CourseTeacher.teacher),
            selectinload(Course.enrollments).selectinload(CourseEnrollment.student),
        )
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


@router.get(
    "",
    response_model=list[CourseSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List courses scoped to authenticated user's role",
    description=(
        "By default returns only active courses so disabled courses remain hidden. "
        "ADMIN can filter by status=active|inactive|all; non-admin roles always see "
        "active courses only."
    ),
)
async def list_courses(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_user)],
    course_status: Annotated[
        Literal["active", "inactive", "all"],
        Query(
            alias="status",
            description="Filter courses by status (ADMIN only: active, inactive, all).",
        ),
    ] = "active",
) -> list[CourseSummarySchema]:
    """Return courses visible to the authenticated user."""
    stmt = (
        select(Course)
        .options(
            selectinload(Course.curriculum_profile),
            selectinload(Course.teachers).selectinload(CourseTeacher.teacher),
            selectinload(Course.enrollments).selectinload(CourseEnrollment.student),
        )
        .order_by(Course.code.asc(), Course.name.asc())
    )

    if current_user.role in (UserRole.SUPERADMIN, UserRole.ADMIN):
        if course_status == "active":
            stmt = stmt.where(Course.is_active.is_(True))
        elif course_status == "inactive":
            stmt = stmt.where(Course.is_active.is_(False))
    elif current_user.role == UserRole.TEACHER:
        stmt = stmt.join(CourseTeacher, CourseTeacher.course_id == Course.id).where(
            CourseTeacher.teacher_id == current_user.id,
            Course.is_active.is_(True),
        )
    elif current_user.role == UserRole.STUDENT:
        stmt = stmt.join(
            CourseEnrollment, CourseEnrollment.course_id == Course.id
        ).where(
            CourseEnrollment.student_id == current_user.id,
            CourseEnrollment.status.in_(
                (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
            ),
            Course.is_active.is_(True),
        )
    elif current_user.role == UserRole.PARENT:
        stmt = (
            stmt.join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
            .join(
                ParentStudentLink,
                ParentStudentLink.student_id == CourseEnrollment.student_id,
            )
            .where(
                ParentStudentLink.parent_id == current_user.id,
                CourseEnrollment.status.in_(
                    (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
                ),
                Course.is_active.is_(True),
            )
        )

    courses = list((await db.execute(stmt)).scalars().unique().all())
    include_students = current_user.role in (
        UserRole.SUPERADMIN,
        UserRole.ADMIN,
        UserRole.TEACHER,
    )
    return [
        _serialize_course(course, include_students=include_students)
        for course in courses
    ]


@router.post(
    "",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create academic course (ADMIN only)",
    description=(
        "Create a course optionally linked to a CurriculumProfile (e.g. GET_3) "
        "and assign initial teachers."
    ),
)
async def create_course(
    payload: CourseCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Create a new academic course."""
    dup_stmt = select(Course.id).where(func.lower(Course.code) == payload.code.lower())
    if (await db.execute(dup_stmt)).scalar_one_or_none() is not None:
        raise ConflictError(
            message="Ya existe un curso con ese código.",
            error_code="COURSE_CODE_ALREADY_EXISTS",
            details={"code": payload.code},
        )

    if payload.curriculum_profile_id is not None:
        prof_stmt = select(CurriculumProfile.id).where(
            CurriculumProfile.id == payload.curriculum_profile_id
        )
        if (await db.execute(prof_stmt)).scalar_one_or_none() is None:
            raise NotFoundError(
                message="Perfil curricular no encontrado.",
                details={"curriculum_profile_id": str(payload.curriculum_profile_id)},
            )

    teacher_ids = list(dict.fromkeys(payload.teacher_ids))
    if teacher_ids:
        t_stmt = select(User).where(User.id.in_(teacher_ids))
        found_teachers = list((await db.execute(t_stmt)).scalars().all())
        if len(found_teachers) != len(teacher_ids):
            raise NotFoundError(message="Uno o más docentes seleccionados no existen.")
        for teacher in found_teachers:
            if teacher.role != UserRole.TEACHER:
                raise BadRequestError(
                    message=(
                        f"El usuario '{teacher.full_name}' no tiene rol docente."
                    ),
                    error_code="INVALID_TEACHER_ROLE",
                )

    course = Course(
        code=payload.code,
        name=payload.name,
        level=payload.level,
        academic_period=payload.academic_period,
        curriculum_profile_id=payload.curriculum_profile_id,
        is_active=True,
    )
    db.add(course)
    await db.flush()

    for tid in teacher_ids:
        db.add(CourseTeacher(course_id=course.id, teacher_id=tid))

    await db.commit()
    reloaded = await _load_course_full(db, course.id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.get(
    "/{course_id}",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_200_OK,
    summary="Get single course detail scoped to authenticated user's role",
)
async def get_course_detail(
    course_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> CourseSummarySchema:
    """Return full course summary if the authenticated user is allowed to view it."""
    course = await _load_course_full(db, course_id)
    if course is None:
        raise NotFoundError(
            message="Curso no encontrado.",
            details={"course_id": str(course_id)},
        )

    if current_user.role in (UserRole.SUPERADMIN, UserRole.ADMIN):
        return _serialize_course(course, include_students=True)

    if not course.is_active:
        raise NotFoundError(
            message="Curso no encontrado.",
            details={"course_id": str(course_id)},
        )

    if current_user.role == UserRole.TEACHER:
        is_assigned = any(
            link.teacher_id == current_user.id for link in course.teachers
        )
        if not is_assigned:
            raise AuthorizationError(
                message="No estás asignado como docente a este curso."
            )
        return _serialize_course(course, include_students=True)

    if current_user.role == UserRole.STUDENT:
        is_enrolled = any(
            enr.student_id == current_user.id
            and enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
            for enr in course.enrollments
        )
        if not is_enrolled:
            raise AuthorizationError(message="No estás matriculado en este curso.")
        return _serialize_course(course, include_students=False)

    if current_user.role == UserRole.PARENT:
        child_ids_result = await db.execute(
            select(ParentStudentLink.student_id).where(
                ParentStudentLink.parent_id == current_user.id
            )
        )
        child_ids = set(child_ids_result.scalars().all())
        has_child_in_course = any(
            enr.student_id in child_ids
            and enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
            for enr in course.enrollments
        )
        if not has_child_in_course:
            raise AuthorizationError(
                message="No tienes alumnos vinculados en este curso."
            )
        return _serialize_course(course, include_students=False)

    raise AuthorizationError(message="Acceso denegado a este curso.")


@router.patch(
    "/{course_id}",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_200_OK,
    summary="Update course status, curriculum profile, or metadata (ADMIN only)",
    description=(
        "Update course active status, link/change/unlink its CurriculumProfile, "
        "or adjust basic course metadata without losing historical enrollments "
        "or homework logs."
    ),
)
async def update_course(
    course_id: uuid.UUID,
    payload: CourseUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Update course properties such as active status or linked curriculum profile."""
    course = await _load_course_full(db, course_id)
    if course is None:
        raise NotFoundError(
            message="Curso no encontrado.",
            details={"course_id": str(course_id)},
        )

    if payload.name is not None:
        course.name = payload.name
    if payload.level is not None:
        course.level = payload.level
    if payload.academic_period is not None:
        course.academic_period = payload.academic_period
    if payload.is_active is not None:
        course.is_active = payload.is_active

    if "curriculum_profile_id" in payload.model_fields_set:
        if payload.curriculum_profile_id is not None:
            prof_stmt = select(CurriculumProfile.id).where(
                CurriculumProfile.id == payload.curriculum_profile_id
            )
            if (await db.execute(prof_stmt)).scalar_one_or_none() is None:
                raise NotFoundError(
                    message="Perfil curricular no encontrado.",
                    details={
                        "curriculum_profile_id": str(payload.curriculum_profile_id)
                    },
                )
        course.curriculum_profile_id = payload.curriculum_profile_id

    await db.commit()
    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.post(
    "/{course_id}/teachers",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a teacher to a course (ADMIN only)",
)
async def assign_teacher_to_course(
    course_id: uuid.UUID,
    payload: CourseTeacherAssignRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Assign an active TEACHER user to an academic course."""
    course = await _load_course_full(db, course_id)
    if course is None:
        raise NotFoundError(
            message="Curso no encontrado.",
            details={"course_id": str(course_id)},
        )

    teacher = (
        await db.execute(select(User).where(User.id == payload.teacher_id))
    ).scalar_one_or_none()
    if teacher is None:
        raise NotFoundError(
            message="Docente no encontrado.",
            details={"teacher_id": str(payload.teacher_id)},
        )
    if teacher.role != UserRole.TEACHER:
        raise BadRequestError(
            message="El usuario indicado no tiene rol de docente.",
            error_code="INVALID_TEACHER_ROLE",
        )

    existing = (
        await db.execute(
            select(CourseTeacher).where(
                CourseTeacher.course_id == course_id,
                CourseTeacher.teacher_id == payload.teacher_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(CourseTeacher(course_id=course_id, teacher_id=payload.teacher_id))
        await db.commit()

    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.delete(
    "/{course_id}/teachers/{teacher_id}",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_200_OK,
    summary="Remove a teacher assignment from a course (ADMIN only)",
)
async def remove_teacher_from_course(
    course_id: uuid.UUID,
    teacher_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Unassign a teacher from a course."""
    link = (
        await db.execute(
            select(CourseTeacher).where(
                CourseTeacher.course_id == course_id,
                CourseTeacher.teacher_id == teacher_id,
            )
        )
    ).scalar_one_or_none()
    if link is None:
        raise NotFoundError(
            message="Asignación docente no encontrada en este curso.",
            details={"course_id": str(course_id), "teacher_id": str(teacher_id)},
        )

    await db.delete(link)
    await db.commit()
    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.post(
    "/{course_id}/enrollments",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Enroll a student in a course (ADMIN only)",
)
async def enroll_student_in_course(
    course_id: uuid.UUID,
    payload: CourseEnrollmentCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Enroll an active STUDENT user in a course with default learning_band='core'."""
    course = await _load_course_full(db, course_id)
    if course is None:
        raise NotFoundError(
            message="Curso no encontrado.",
            details={"course_id": str(course_id)},
        )

    student = (
        await db.execute(select(User).where(User.id == payload.student_id))
    ).scalar_one_or_none()
    if student is None:
        raise NotFoundError(
            message="Alumno no encontrado.",
            details={"student_id": str(payload.student_id)},
        )
    if student.role != UserRole.STUDENT:
        raise BadRequestError(
            message="El usuario indicado no tiene rol de alumno.",
            error_code="INVALID_STUDENT_ROLE",
        )

    if payload.summer_profile_id is not None:
        sp_stmt = select(CurriculumProfile.id).where(
            CurriculumProfile.id == payload.summer_profile_id
        )
        if (await db.execute(sp_stmt)).scalar_one_or_none() is None:
            raise NotFoundError(
                message="Perfil curricular de verano no encontrado.",
                details={"summer_profile_id": str(payload.summer_profile_id)},
            )

    existing = (
        await db.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == payload.student_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            CourseEnrollment(
                course_id=course_id,
                student_id=payload.student_id,
                status=payload.status,
                learning_band=LearningBand.CORE,
                summer_profile_id=payload.summer_profile_id,
            )
        )
    else:
        existing.status = payload.status
        if payload.summer_profile_id is not None:
            existing.summer_profile_id = payload.summer_profile_id

    await db.commit()
    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.patch(
    "/{course_id}/enrollments/{student_id}",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_200_OK,
    summary="Update student enrollment status or summer review level (ADMIN or assigned TEACHER)",
)
async def update_student_enrollment(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    payload: CourseEnrollmentUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_teacher_or_admin)],
) -> CourseSummarySchema:
    """Allow ADMIN or assigned TEACHER to update enrollment status or summer_profile_id."""
    if current_user.role == UserRole.TEACHER:
        assigned = (
            await db.execute(
                select(CourseTeacher.id).where(
                    CourseTeacher.course_id == course_id,
                    CourseTeacher.teacher_id == current_user.id,
                )
            )
        ).scalar_one_or_none()
        if assigned is None:
            raise AuthorizationError(
                message="No estás asignado como docente a este curso."
            )

    enrollment = (
        await db.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == student_id,
            )
        )
    ).scalar_one_or_none()
    if enrollment is None:
        raise NotFoundError(
            message="Matrícula no encontrada en este curso.",
            details={"course_id": str(course_id), "student_id": str(student_id)},
        )

    if payload.status is not None:
        enrollment.status = payload.status
    if "summer_profile_id" in payload.model_fields_set:
        if payload.summer_profile_id is not None:
            sp_stmt = select(CurriculumProfile.id).where(
                CurriculumProfile.id == payload.summer_profile_id
            )
            if (await db.execute(sp_stmt)).scalar_one_or_none() is None:
                raise NotFoundError(
                    message="Perfil curricular de verano no encontrado.",
                    details={"summer_profile_id": str(payload.summer_profile_id)},
                )
        enrollment.summer_profile_id = payload.summer_profile_id

    await db.commit()
    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)


@router.delete(
    "/{course_id}/enrollments/{student_id}",
    response_model=CourseSummarySchema,
    status_code=status.HTTP_200_OK,
    summary="Remove a student enrollment from a course (ADMIN only)",
)
async def remove_student_from_course(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> CourseSummarySchema:
    """Remove a student's enrollment from a course."""
    enrollment = (
        await db.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == student_id,
            )
        )
    ).scalar_one_or_none()
    if enrollment is None:
        raise NotFoundError(
            message="Matrícula no encontrada en este curso.",
            details={"course_id": str(course_id), "student_id": str(student_id)},
        )

    await db.delete(enrollment)
    await db.commit()
    reloaded = await _load_course_full(db, course_id)
    assert reloaded is not None
    return _serialize_course(reloaded, include_students=True)
