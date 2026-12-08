"""ADMIN-only user management backoffice endpoints (/api/v1/users/*) for HW-DEMO-01."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import hash_password, require_role
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)
from app.schemas.auth import MessageResponse
from app.schemas.users import (
    AdminUserCreateRequest,
    AdminUserSchema,
    AdminUserUpdateRequest,
    UserCourseBriefSchema,
)

router = APIRouter()
require_admin = require_role(UserRole.ADMIN)


def _serialize_admin_user(user: User) -> AdminUserSchema:
    courses: list[UserCourseBriefSchema] = []
    for assignment in user.teaching_assignments:
        if assignment.course is not None:
            courses.append(
                UserCourseBriefSchema(
                    id=assignment.course.id,
                    code=assignment.course.code,
                    name=assignment.course.name,
                    level=assignment.course.level,
                    relation="teacher",
                )
            )
    for enrollment in user.enrollments:
        if (
            enrollment.course is not None
            and enrollment.status == EnrollmentStatus.ACTIVE
        ):
            courses.append(
                UserCourseBriefSchema(
                    id=enrollment.course.id,
                    code=enrollment.course.code,
                    name=enrollment.course.name,
                    level=enrollment.course.level,
                    relation="student",
                )
            )

    courses.sort(key=lambda c: c.code)
    return AdminUserSchema(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        birth_date=user.birth_date,
        courses=courses,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def _load_user_with_courses(
    db: AsyncSession, user_id: uuid.UUID
) -> User | None:
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.teaching_assignments).selectinload(CourseTeacher.course),
            selectinload(User.enrollments).selectinload(CourseEnrollment.course),
        )
        .execution_options(populate_existing=True)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def _validate_course_ids(
    db: AsyncSession, course_ids: list[uuid.UUID]
) -> list[uuid.UUID]:
    deduped = list(dict.fromkeys(course_ids))
    if not deduped:
        return []
    stmt = select(Course.id).where(Course.id.in_(deduped))
    found = set((await db.execute(stmt)).scalars().all())
    missing = [str(cid) for cid in deduped if cid not in found]
    if missing:
        raise NotFoundError(
            message="Uno o más cursos seleccionados no existen.",
            details={"missing_course_ids": missing},
        )
    return deduped


async def _sync_user_courses(
    db: AsyncSession,
    *,
    user: User,
    course_ids: list[uuid.UUID],
) -> None:
    """Assign courses as teacher or enroll as student (default learning_band='core')."""
    target_ids = set(course_ids)

    if user.role == UserRole.TEACHER:
        existing_stmt = select(CourseTeacher).where(CourseTeacher.teacher_id == user.id)
        existing_rows = list((await db.execute(existing_stmt)).scalars().all())
        existing_ids = {row.course_id for row in existing_rows}

        for row in existing_rows:
            if row.course_id not in target_ids:
                await db.delete(row)

        for cid in course_ids:
            if cid not in existing_ids:
                db.add(CourseTeacher(course_id=cid, teacher_id=user.id))

    elif user.role == UserRole.STUDENT:
        existing_enr_stmt = select(CourseEnrollment).where(
            CourseEnrollment.student_id == user.id
        )
        existing_enr_rows = list((await db.execute(existing_enr_stmt)).scalars().all())
        by_course = {row.course_id: row for row in existing_enr_rows}

        for enr_row in existing_enr_rows:
            if enr_row.course_id not in target_ids:
                await db.delete(enr_row)

        for cid in course_ids:
            existing_row = by_course.get(cid)
            if existing_row is None:
                db.add(
                    CourseEnrollment(
                        course_id=cid,
                        student_id=user.id,
                        status=EnrollmentStatus.ACTIVE,
                        learning_band=LearningBand.CORE,
                    )
                )
            elif existing_row.status != EnrollmentStatus.ACTIVE:
                existing_row.status = EnrollmentStatus.ACTIVE

    await db.flush()


@router.get(
    "",
    response_model=list[AdminUserSchema],
    status_code=status.HTTP_200_OK,
    summary="List institutional users (ADMIN only)",
    description=(
        "List users with optional search query (q) and role filter, including "
        "assigned/enrolled courses. Never exposes password hashes or plaintext DNI."
    ),
)
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    role: Annotated[UserRole | None, Query()] = None,
) -> list[AdminUserSchema]:
    """List users filtered by optional search string and role."""
    stmt = (
        select(User)
        .options(
            selectinload(User.teaching_assignments).selectinload(CourseTeacher.course),
            selectinload(User.enrollments).selectinload(CourseEnrollment.course),
        )
        .order_by(User.created_at.desc(), User.full_name.asc())
    )

    if role is not None:
        stmt = stmt.where(User.role == role)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                User.first_name.ilike(pattern),
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
            )
        )

    users = list((await db.execute(stmt)).scalars().all())
    return [_serialize_admin_user(user) for user in users]


@router.post(
    "",
    response_model=AdminUserSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create institutional user with DNI as initial password (ADMIN only)",
    description=(
        "Create a user account whose initial password is their DNI, immediately "
        "hashed with hashlib.scrypt + random salt. Optionally assigns courses "
        "to teachers or enrolls students with learning_band='core'."
    ),
)
async def create_user(
    payload: AdminUserCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _current_admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSchema:
    """Create a new user with scrypt-hashed DNI and optional course links."""
    existing_stmt = select(User.id).where(func.lower(User.email) == payload.email)
    if (await db.execute(existing_stmt)).scalar_one_or_none() is not None:
        raise ConflictError(
            message="Ya existe un usuario registrado con ese correo electrónico.",
            error_code="USER_EMAIL_ALREADY_EXISTS",
            details={"email": payload.email},
        )

    valid_course_ids = await _validate_course_ids(db, payload.course_ids)

    user = User(
        email=payload.email,
        first_name=payload.first_name,
        full_name=payload.full_name,
        password_hash=hash_password(payload.dni),
        role=payload.role,
        is_active=True,
        birth_date=payload.birth_date,
    )
    db.add(user)
    await db.flush()

    if valid_course_ids:
        await _sync_user_courses(db, user=user, course_ids=valid_course_ids)

    await db.commit()
    reloaded = await _load_user_with_courses(db, user.id)
    assert reloaded is not None
    return _serialize_admin_user(reloaded)


@router.patch(
    "/{user_id}",
    response_model=AdminUserSchema,
    status_code=status.HTTP_200_OK,
    summary="Update institutional user (ADMIN only)",
    description=(
        "Update user profile fields, activation status, optional password reset, "
        "and course assignments/enrollments."
    ),
)
async def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSchema:
    """Update an existing user account."""
    user = await _load_user_with_courses(db, user_id)
    if user is None:
        raise NotFoundError(
            message="Usuario no encontrado.",
            details={"user_id": str(user_id)},
        )

    if user.id == current_admin.id:
        if payload.is_active is False:
            raise BadRequestError(
                message="No puedes desactivar tu propia cuenta de administrador.",
                error_code="CANNOT_DEACTIVATE_SELF",
            )
        if payload.role is not None and payload.role != UserRole.ADMIN:
            raise BadRequestError(
                message="No puedes cambiar tu propio rol de administrador.",
                error_code="CANNOT_DEMOTE_SELF",
            )

    if payload.email is not None and payload.email != user.email.lower():
        dup_stmt = select(User.id).where(
            func.lower(User.email) == payload.email,
            User.id != user.id,
        )
        if (await db.execute(dup_stmt)).scalar_one_or_none() is not None:
            raise ConflictError(
                message="Ya existe otro usuario con ese correo electrónico.",
                error_code="USER_EMAIL_ALREADY_EXISTS",
                details={"email": payload.email},
            )
        user.email = payload.email

    if payload.first_name is not None:
        user.first_name = payload.first_name
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if "birth_date" in payload.model_fields_set:
        user.birth_date = payload.birth_date
    if payload.reset_password is not None:
        user.password_hash = hash_password(payload.reset_password)

    if payload.course_ids is not None:
        valid_course_ids = await _validate_course_ids(db, payload.course_ids)
        await _sync_user_courses(db, user=user, course_ids=valid_course_ids)

    await db.commit()
    reloaded = await _load_user_with_courses(db, user.id)
    assert reloaded is not None
    return _serialize_admin_user(reloaded)


@router.delete(
    "/{user_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate institutional user account (ADMIN only)",
    description=(
        "Deactivate a user account (protecting against self-deactivation of the "
        "active admin) so credentials and JWT sessions are immediately revoked "
        "while preserving academic audit history."
    ),
)
async def delete_user(
    user_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_admin: Annotated[User, Depends(require_admin)],
) -> MessageResponse:
    """Deactivate a user account safely."""
    if user_id == current_admin.id:
        raise BadRequestError(
            message="No puedes eliminar ni desactivar tu propia cuenta activa.",
            error_code="CANNOT_DELETE_SELF",
        )

    stmt = select(User).where(User.id == user_id)
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None:
        raise NotFoundError(
            message="Usuario no encontrado.",
            details={"user_id": str(user_id)},
        )

    user.is_active = False
    await db.commit()
    return MessageResponse(message=f"Usuario '{user.full_name}' desactivado.")
