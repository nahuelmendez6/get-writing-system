"""ADMIN-only user management backoffice endpoints (/api/v1/users/*)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit import record_audit_event
from app.core.database import get_db_session
from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.core.security import hash_password, require_role
from app.core.student_code import (
    STUDENT_CODE_ONLY_HASH,
    build_parent_initial_password,
    generate_initial_password,
    generate_unique_student_code,
    normalize_student_access_code,
)
from app.core.welcome_email import WelcomeEmailSender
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
from app.models.audit import AuditLogLevel
from app.schemas.auth import MessageResponse
from app.schemas.users import (
    AdminUserCreateRequest,
    AdminUserSchema,
    AdminUserUpdateRequest,
    CredentialsDeliverySchema,
    InlineParentCredentialsSchema,
    LinkedUserBriefSchema,
    UserCourseBriefSchema,
)

router = APIRouter()
require_admin = require_role(UserRole.SUPERADMIN, UserRole.ADMIN)


def _serialize_admin_user(
    user: User,
    *,
    generated_initial_password_hint: str | None = None,
    credentials_delivery: CredentialsDeliverySchema | None = None,
    inline_parent_credentials: InlineParentCredentialsSchema | None = None,
) -> AdminUserSchema:
    courses: list[UserCourseBriefSchema] = []
    for assignment in user.teaching_assignments:
        if assignment.course is not None and assignment.course.is_active:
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
            and enrollment.course.is_active
            and enrollment.status
            in (
                EnrollmentStatus.ACTIVE,
                EnrollmentStatus.PRE_ENROLLED,
            )
        ):
            courses.append(
                UserCourseBriefSchema(
                    id=enrollment.course.id,
                    code=enrollment.course.code,
                    name=enrollment.course.name,
                    level=enrollment.course.level,
                    relation="student",
                    enrollment_status=enrollment.status,
                    summer_profile_id=enrollment.summer_profile_id,
                )
            )

    courses.sort(key=lambda c: c.code)

    linked_parents = [
        LinkedUserBriefSchema(
            id=link.parent.id,
            first_name=link.parent.first_name,
            full_name=link.parent.full_name,
            email=link.parent.email,
            relationship_label=link.relationship_label,
        )
        for link in (user.parent_links or [])
        if link.parent is not None
    ]
    linked_parents.sort(key=lambda p: p.full_name)

    linked_children = [
        LinkedUserBriefSchema(
            id=link.student.id,
            first_name=link.student.first_name,
            full_name=link.student.full_name,
            email=link.student.email,
            student_access_code=link.student.student_access_code,
            school_grade=link.student.school_grade,
            relationship_label=link.relationship_label,
        )
        for link in (user.children_links or [])
        if link.student is not None
    ]
    linked_children.sort(key=lambda c: c.full_name)

    return AdminUserSchema(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        birth_date=user.birth_date,
        school_grade=user.school_grade,
        student_access_code=user.student_access_code,
        courses=courses,
        linked_parents=linked_parents,
        linked_children=linked_children,
        generated_initial_password_hint=generated_initial_password_hint,
        credentials_delivery=credentials_delivery,
        inline_parent_credentials=inline_parent_credentials,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def _load_user_full(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.teaching_assignments).selectinload(CourseTeacher.course),
            selectinload(User.enrollments).selectinload(CourseEnrollment.course),
            selectinload(User.parent_links).selectinload(ParentStudentLink.parent),
            selectinload(User.children_links).selectinload(ParentStudentLink.student),
        )
        .execution_options(populate_existing=True)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def _validate_course_ids(
    db: AsyncSession, course_ids: list[uuid.UUID]
) -> list[Course]:
    deduped = list(dict.fromkeys(course_ids))
    if not deduped:
        return []
    stmt = select(Course).where(Course.id.in_(deduped))
    found = list((await db.execute(stmt)).scalars().all())
    by_id = {c.id: c for c in found}
    missing = [str(cid) for cid in deduped if cid not in by_id]
    if missing:
        raise NotFoundError(
            message="Uno o más cursos seleccionados no existen.",
            details={"missing_course_ids": missing},
        )
    return [by_id[cid] for cid in deduped]


async def _validate_summer_profile(
    db: AsyncSession, summer_profile_id: uuid.UUID | None
) -> None:
    if summer_profile_id is None:
        return
    stmt = select(CurriculumProfile.id).where(CurriculumProfile.id == summer_profile_id)
    if (await db.execute(stmt)).scalar_one_or_none() is None:
        raise NotFoundError(
            message="El perfil curricular de verano seleccionado no existe.",
            details={"summer_profile_id": str(summer_profile_id)},
        )


async def _validate_users_with_role(
    db: AsyncSession,
    user_ids: list[uuid.UUID],
    expected_role: UserRole,
    label: str,
) -> list[User]:
    deduped = list(dict.fromkeys(user_ids))
    if not deduped:
        return []
    stmt = select(User).where(User.id.in_(deduped))
    found = list((await db.execute(stmt)).scalars().all())
    by_id = {u.id: u for u in found}
    missing = [str(uid) for uid in deduped if uid not in by_id]
    if missing:
        raise NotFoundError(
            message=f"Uno o más {label} seleccionados no existen.",
            details={"missing_user_ids": missing},
        )
    ordered = [by_id[uid] for uid in deduped]
    for u in ordered:
        if u.role != expected_role:
            raise BadRequestError(
                message=f"El usuario '{u.full_name}' no tiene rol {expected_role.value}.",
                error_code="INVALID_LINKED_USER_ROLE",
            )
    return ordered


async def _sync_user_courses(
    db: AsyncSession,
    *,
    user: User,
    course_ids: list[uuid.UUID],
    enrollment_status: EnrollmentStatus = EnrollmentStatus.ACTIVE,
    summer_profile_id: uuid.UUID | None = None,
    update_summer_profile: bool = False,
) -> None:
    """Assign courses as teacher or enroll as student (default learning_band='core')."""
    target_ids = set(course_ids)

    if user.role == UserRole.TEACHER:
        existing_stmt = (
            select(CourseTeacher)
            .join(Course, Course.id == CourseTeacher.course_id)
            .where(
                CourseTeacher.teacher_id == user.id,
                Course.is_active.is_(True),
            )
        )
        existing_rows = list((await db.execute(existing_stmt)).scalars().all())
        existing_ids = {row.course_id for row in existing_rows}

        for row in existing_rows:
            if row.course_id not in target_ids:
                await db.delete(row)

        for cid in course_ids:
            if cid not in existing_ids:
                db.add(CourseTeacher(course_id=cid, teacher_id=user.id))

    elif user.role == UserRole.STUDENT:
        existing_enr_stmt = (
            select(CourseEnrollment)
            .join(Course, Course.id == CourseEnrollment.course_id)
            .where(
                CourseEnrollment.student_id == user.id,
                Course.is_active.is_(True),
            )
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
                        status=enrollment_status,
                        learning_band=LearningBand.CORE,
                        summer_profile_id=summer_profile_id,
                    )
                )
            else:
                existing_row.status = enrollment_status
                if update_summer_profile:
                    existing_row.summer_profile_id = summer_profile_id

    await db.flush()


async def _sync_parent_children(
    db: AsyncSession,
    *,
    parent: User,
    student_ids: list[uuid.UUID],
) -> None:
    target_ids = set(student_ids)
    existing_stmt = select(ParentStudentLink).where(
        ParentStudentLink.parent_id == parent.id
    )
    existing_rows = list((await db.execute(existing_stmt)).scalars().all())
    existing_ids = {row.student_id for row in existing_rows}

    for row in existing_rows:
        if row.student_id not in target_ids:
            await db.delete(row)

    for sid in student_ids:
        if sid not in existing_ids:
            db.add(ParentStudentLink(parent_id=parent.id, student_id=sid))

    await db.flush()


async def _sync_student_parents(
    db: AsyncSession,
    *,
    student: User,
    parent_ids: list[uuid.UUID],
) -> None:
    target_ids = set(parent_ids)
    existing_stmt = select(ParentStudentLink).where(
        ParentStudentLink.student_id == student.id
    )
    existing_rows = list((await db.execute(existing_stmt)).scalars().all())
    existing_ids = {row.parent_id for row in existing_rows}

    for row in existing_rows:
        if row.parent_id not in target_ids:
            await db.delete(row)

    for pid in parent_ids:
        if pid not in existing_ids:
            db.add(ParentStudentLink(parent_id=pid, student_id=student.id))

    await db.flush()


async def _ensure_email_unique(
    db: AsyncSession,
    email: str,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    stmt = select(User.id).where(
        User.email.is_not(None),
        func.lower(User.email) == email.lower(),
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await db.execute(stmt)).scalar_one_or_none() is not None:
        raise ConflictError(
            message="Ya existe un usuario registrado con ese correo electrónico.",
            error_code="USER_EMAIL_ALREADY_EXISTS",
            details={"email": email},
        )


async def _ensure_student_code_unique(
    db: AsyncSession,
    code: str,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    stmt = select(User.id).where(
        User.student_access_code.is_not(None),
        func.upper(User.student_access_code) == code.upper(),
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await db.execute(stmt)).scalar_one_or_none() is not None:
        raise ConflictError(
            message="Ya existe un alumno con ese código de acceso.",
            error_code="STUDENT_CODE_ALREADY_EXISTS",
            details={"student_access_code": code},
        )


@router.get(
    "",
    response_model=list[AdminUserSchema],
    status_code=status.HTTP_200_OK,
    summary="List institutional users (ADMIN only)",
    description=(
        "List users with optional search query (q) and role filter, including "
        "assigned/enrolled courses and parent-child links. Never exposes password "
        "hashes or plaintext DNI."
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
            selectinload(User.parent_links).selectinload(ParentStudentLink.parent),
            selectinload(User.children_links).selectinload(ParentStudentLink.student),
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
                User.student_access_code.ilike(pattern),
                User.school_grade.ilike(pattern),
            )
        )

    users = list((await db.execute(stmt)).scalars().all())
    return [_serialize_admin_user(user) for user in users]


@router.post(
    "",
    response_model=AdminUserSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create institutional user (ADMIN only)",
    description=(
        "Create admin/teacher (initial password = DNI), student (auto-generated "
        "access code, optional email for Teens, optional parent assignment), or "
        "parent (initial password auto-generated from linked student's nombre+apellido)."
    ),
)
async def create_user(
    payload: AdminUserCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSchema:
    """Create a new institutional account following role-specific credential rules."""
    if (
        payload.role == UserRole.SUPERADMIN
        and current_admin.role != UserRole.SUPERADMIN
    ):
        raise AuthorizationError(
            message="Solo un superadmin puede crear cuentas con rol superadmin.",
            error_code="SUPERADMIN_REQUIRED",
        )
    if payload.email is not None:
        await _ensure_email_unique(db, payload.email)

    valid_courses = await _validate_course_ids(db, payload.course_ids)
    await _validate_summer_profile(db, payload.summer_profile_id)

    generated_hint: str | None = None
    initial_password_plain: str | None = None
    password_auto_generated = False
    student_access_code: str | None = None
    linked_children: list[User] = []
    linked_parents: list[User] = []
    created_inline_parent: User | None = None
    inline_parent_initial_pw: str | None = None

    if payload.role == UserRole.PARENT:
        linked_children = await _validate_users_with_role(
            db,
            payload.child_student_ids,
            UserRole.STUDENT,
            label="estudiantes",
        )
        if payload.dni:
            initial_password_plain = payload.dni
        elif linked_children:
            initial_password_plain = build_parent_initial_password(
                linked_children[0].full_name,
                linked_children[0].first_name,
            )
            generated_hint = initial_password_plain
            password_auto_generated = True
        else:
            initial_password_plain = generate_initial_password()
            generated_hint = initial_password_plain
            password_auto_generated = True
        password_hash = hash_password(initial_password_plain)
    elif payload.role == UserRole.STUDENT:
        if payload.student_access_code:
            student_access_code = normalize_student_access_code(
                payload.student_access_code
            )
            if len(student_access_code) < 3:
                raise BadRequestError(
                    message="El código de alumno debe tener al menos 3 caracteres.",
                    error_code="INVALID_STUDENT_CODE",
                )
            await _ensure_student_code_unique(db, student_access_code)
        else:
            primary_course_code = valid_courses[0].code if valid_courses else None
            student_access_code = await generate_unique_student_code(
                db,
                first_name=payload.first_name,
                course_code=primary_course_code,
            )

        if payload.dni:
            initial_password_plain = payload.dni
            password_hash = hash_password(payload.dni)
        elif payload.email:
            initial_password_plain = generate_initial_password()
            generated_hint = initial_password_plain
            password_auto_generated = True
            password_hash = hash_password(initial_password_plain)
        else:
            password_hash = STUDENT_CODE_ONLY_HASH

        if payload.parent_ids:
            linked_parents = await _validate_users_with_role(
                db,
                payload.parent_ids,
                UserRole.PARENT,
                label="padres/tutores",
            )
    else:
        if payload.dni:
            initial_password_plain = payload.dni
        else:
            initial_password_plain = generate_initial_password()
            generated_hint = initial_password_plain
            password_auto_generated = True
        password_hash = hash_password(initial_password_plain)

    user = User(
        email=payload.email,
        first_name=payload.first_name,
        full_name=payload.full_name,
        password_hash=password_hash,
        role=payload.role,
        is_active=True,
        birth_date=payload.birth_date,
        school_grade=payload.school_grade,
        student_access_code=student_access_code,
    )
    db.add(user)
    await db.flush()

    if valid_courses and payload.role in (UserRole.TEACHER, UserRole.STUDENT):
        await _sync_user_courses(
            db,
            user=user,
            course_ids=[c.id for c in valid_courses],
            enrollment_status=payload.enrollment_status,
            summer_profile_id=payload.summer_profile_id,
            update_summer_profile=True,
        )

    if payload.role == UserRole.PARENT and linked_children:
        await _sync_parent_children(
            db,
            parent=user,
            student_ids=[c.id for c in linked_children],
        )

    if payload.role == UserRole.STUDENT:
        parent_ids_to_link = [p.id for p in linked_parents]

        if payload.parent_assignment is not None:
            pa = payload.parent_assignment
            if pa.existing_parent_id is not None:
                found_parents = await _validate_users_with_role(
                    db,
                    [pa.existing_parent_id],
                    UserRole.PARENT,
                    label="padre/tutor",
                )
                parent_user = found_parents[0]
                if parent_user.id not in parent_ids_to_link:
                    db.add(
                        ParentStudentLink(
                            parent_id=parent_user.id,
                            student_id=user.id,
                            relationship_label=pa.relationship_label,
                        )
                    )
            elif pa.create_parent is not None:
                cp = pa.create_parent
                await _ensure_email_unique(db, cp.email)
                parent_initial_pw = build_parent_initial_password(
                    user.full_name,
                    user.first_name,
                )
                new_parent = User(
                    email=cp.email,
                    first_name=cp.first_name,
                    full_name=cp.full_name,
                    password_hash=hash_password(parent_initial_pw),
                    role=UserRole.PARENT,
                    is_active=True,
                )
                db.add(new_parent)
                await db.flush()
                db.add(
                    ParentStudentLink(
                        parent_id=new_parent.id,
                        student_id=user.id,
                        relationship_label=(
                            cp.relationship_label or pa.relationship_label
                        ),
                    )
                )
                created_inline_parent = new_parent
                inline_parent_initial_pw = parent_initial_pw
                if generated_hint is None:
                    generated_hint = parent_initial_pw

        if parent_ids_to_link:
            for pid in parent_ids_to_link:
                db.add(ParentStudentLink(parent_id=pid, student_id=user.id))
            await db.flush()

    await record_audit_event(
        db,
        category="users",
        action="users.created",
        message=f"Cuenta creada con rol '{user.role.value}'.",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        target_type="user",
        target_id=str(user.id),
        details={
            "role": user.role.value,
            "password_auto_generated": password_auto_generated,
        },
    )
    await db.commit()
    reloaded = await _load_user_full(db, user.id)
    assert reloaded is not None

    linked_children_lines: list[str] | None = None
    if reloaded.role == UserRole.PARENT and reloaded.children_links:
        linked_children_lines = [
            (
                f"{link.student.full_name} (código: {link.student.student_access_code})"
                if link.student.student_access_code
                else link.student.full_name
            )
            for link in reloaded.children_links
            if link.student is not None
        ]

    welcome_result = await WelcomeEmailSender.send_welcome_credentials(
        first_name=reloaded.first_name,
        full_name=reloaded.full_name,
        role=reloaded.role,
        recipient_email=reloaded.email,
        initial_password=initial_password_plain,
        student_access_code=reloaded.student_access_code,
        linked_children_lines=linked_children_lines,
        send_email=payload.send_welcome_email,
    )
    credentials_delivery = CredentialsDeliverySchema(
        login_email=reloaded.email,
        initial_password=initial_password_plain,
        password_auto_generated=password_auto_generated,
        student_access_code=reloaded.student_access_code,
        email_sent=welcome_result.email_sent,
        delivery_channel=welcome_result.delivery_channel,
        recipient_email=welcome_result.recipient_email,
        detail=welcome_result.detail,
        shareable_message=welcome_result.shareable_message,
    )

    if reloaded.email and payload.send_welcome_email:
        await record_audit_event(
            db,
            category="users",
            action=(
                "users.welcome_email_sent"
                if welcome_result.email_sent
                else "users.welcome_email_fallback"
            ),
            message=(
                f"Correo de bienvenida ({reloaded.role.value}): "
                f"canal '{welcome_result.delivery_channel}'."
            ),
            level=(
                AuditLogLevel.INFO
                if welcome_result.email_sent
                else AuditLogLevel.WARNING
            ),
            actor_user_id=current_admin.id,
            actor_role=current_admin.role.value,
            target_type="user",
            target_id=str(reloaded.id),
            details={"delivery_channel": welcome_result.delivery_channel},
            commit=True,
        )

    inline_parent_creds: InlineParentCredentialsSchema | None = None
    if (
        created_inline_parent is not None
        and inline_parent_initial_pw is not None
        and created_inline_parent.email is not None
    ):
        child_line = (
            f"{reloaded.full_name} (código: {reloaded.student_access_code})"
            if reloaded.student_access_code
            else reloaded.full_name
        )
        parent_welcome = await WelcomeEmailSender.send_welcome_credentials(
            first_name=created_inline_parent.first_name,
            full_name=created_inline_parent.full_name,
            role=UserRole.PARENT,
            recipient_email=created_inline_parent.email,
            initial_password=inline_parent_initial_pw,
            linked_children_lines=[child_line],
            send_email=payload.send_welcome_email,
        )
        inline_parent_creds = InlineParentCredentialsSchema(
            parent_id=created_inline_parent.id,
            full_name=created_inline_parent.full_name,
            email=created_inline_parent.email,
            initial_password=inline_parent_initial_pw,
            email_sent=parent_welcome.email_sent,
            delivery_channel=parent_welcome.delivery_channel,
            detail=parent_welcome.detail,
            shareable_message=parent_welcome.shareable_message,
        )
        if payload.send_welcome_email:
            await record_audit_event(
                db,
                category="users",
                action=(
                    "users.welcome_email_sent"
                    if parent_welcome.email_sent
                    else "users.welcome_email_fallback"
                ),
                message=(
                    f"Correo de bienvenida (parent inline): "
                    f"canal '{parent_welcome.delivery_channel}'."
                ),
                level=(
                    AuditLogLevel.INFO
                    if parent_welcome.email_sent
                    else AuditLogLevel.WARNING
                ),
                actor_user_id=current_admin.id,
                actor_role=current_admin.role.value,
                target_type="user",
                target_id=str(created_inline_parent.id),
                details={"delivery_channel": parent_welcome.delivery_channel},
                commit=True,
            )

    return _serialize_admin_user(
        reloaded,
        generated_initial_password_hint=generated_hint,
        credentials_delivery=credentials_delivery,
        inline_parent_credentials=inline_parent_creds,
    )


@router.patch(
    "/{user_id}",
    response_model=AdminUserSchema,
    status_code=status.HTTP_200_OK,
    summary="Update institutional user (ADMIN only)",
    description=(
        "Update user profile fields, school_grade, student_access_code, "
        "activation status, optional password reset, parent-child links, and "
        "course assignments/enrollments."
    ),
)
async def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSchema:
    """Update an existing user account."""
    user = await _load_user_full(db, user_id)
    if user is None:
        raise NotFoundError(
            message="Usuario no encontrado.",
            details={"user_id": str(user_id)},
        )

    if (
        user.role == UserRole.SUPERADMIN
        and current_admin.role != UserRole.SUPERADMIN
    ):
        raise AuthorizationError(
            message="Solo un superadmin puede modificar una cuenta superadmin.",
            error_code="SUPERADMIN_REQUIRED",
        )
    if (
        payload.role == UserRole.SUPERADMIN
        and current_admin.role != UserRole.SUPERADMIN
    ):
        raise AuthorizationError(
            message="Solo un superadmin puede asignar el rol superadmin.",
            error_code="SUPERADMIN_REQUIRED",
        )

    if user.id == current_admin.id:
        if payload.is_active is False:
            raise BadRequestError(
                message="No puedes desactivar tu propia cuenta de administrador.",
                error_code="CANNOT_DEACTIVATE_SELF",
            )
        if payload.role is not None and payload.role != current_admin.role:
            raise BadRequestError(
                message="No puedes cambiar tu propio rol de administrador.",
                error_code="CANNOT_DEMOTE_SELF",
            )

    effective_role = payload.role or user.role

    if "email" in payload.model_fields_set:
        if payload.email is None and effective_role != UserRole.STUDENT:
            raise BadRequestError(
                message="El correo electrónico es obligatorio para este rol.",
                error_code="EMAIL_REQUIRED_FOR_ROLE",
            )
        if payload.email is not None and (
            user.email is None or payload.email != user.email.lower()
        ):
            await _ensure_email_unique(db, payload.email, exclude_user_id=user.id)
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
    if "school_grade" in payload.model_fields_set:
        user.school_grade = payload.school_grade
    if "student_access_code" in payload.model_fields_set:
        if payload.student_access_code is None:
            user.student_access_code = None
        else:
            normalized = normalize_student_access_code(payload.student_access_code)
            if len(normalized) < 3:
                raise BadRequestError(
                    message="El código de alumno debe tener al menos 3 caracteres.",
                    error_code="INVALID_STUDENT_CODE",
                )
            await _ensure_student_code_unique(db, normalized, exclude_user_id=user.id)
            user.student_access_code = normalized
    if payload.reset_password is not None:
        user.password_hash = hash_password(payload.reset_password)

    if "summer_profile_id" in payload.model_fields_set:
        await _validate_summer_profile(db, payload.summer_profile_id)

    if payload.course_ids is not None:
        valid_courses = await _validate_course_ids(db, payload.course_ids)
        await _sync_user_courses(
            db,
            user=user,
            course_ids=[c.id for c in valid_courses],
            enrollment_status=payload.enrollment_status or EnrollmentStatus.ACTIVE,
            summer_profile_id=payload.summer_profile_id,
            update_summer_profile=("summer_profile_id" in payload.model_fields_set),
        )
    elif user.role == UserRole.STUDENT and (
        payload.enrollment_status is not None
        or "summer_profile_id" in payload.model_fields_set
    ):
        for enr in user.enrollments:
            if payload.enrollment_status is not None:
                enr.status = payload.enrollment_status
            if "summer_profile_id" in payload.model_fields_set:
                enr.summer_profile_id = payload.summer_profile_id
        await db.flush()

    if payload.child_student_ids is not None and user.role == UserRole.PARENT:
        children = await _validate_users_with_role(
            db,
            payload.child_student_ids,
            UserRole.STUDENT,
            label="estudiantes",
        )
        await _sync_parent_children(
            db, parent=user, student_ids=[c.id for c in children]
        )

    if payload.parent_ids is not None and user.role == UserRole.STUDENT:
        parents = await _validate_users_with_role(
            db,
            payload.parent_ids,
            UserRole.PARENT,
            label="padres/tutores",
        )
        await _sync_student_parents(
            db, student=user, parent_ids=[p.id for p in parents]
        )

    await record_audit_event(
        db,
        category="users",
        action="users.updated",
        message=(
            f"Cuenta actualizada (rol '{user.role.value}', activo={user.is_active})."
        ),
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        target_type="user",
        target_id=str(user.id),
        details={
            "role": user.role.value,
            "is_active": user.is_active,
            "password_reset": payload.reset_password is not None,
        },
    )
    await db.commit()
    reloaded = await _load_user_full(db, user.id)
    assert reloaded is not None
    return _serialize_admin_user(reloaded)


@router.post(
    "/{user_id}/regenerate-student-code",
    response_model=AdminUserSchema,
    status_code=status.HTTP_200_OK,
    summary="Regenerate a student's simplified access code (ADMIN only)",
)
async def regenerate_student_code(
    user_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_admin: Annotated[User, Depends(require_admin)],
) -> AdminUserSchema:
    """Regenerate a unique course+name+number access code for a STUDENT."""
    user = await _load_user_full(db, user_id)
    if user is None:
        raise NotFoundError(
            message="Usuario no encontrado.",
            details={"user_id": str(user_id)},
        )
    if user.role != UserRole.STUDENT:
        raise BadRequestError(
            message="Solo los alumnos tienen código de acceso simplificado.",
            error_code="NOT_A_STUDENT",
        )

    active_courses = [
        enr.course.code
        for enr in user.enrollments
        if enr.course is not None
        and enr.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
    ]
    primary_course_code = sorted(active_courses)[0] if active_courses else None

    user.student_access_code = await generate_unique_student_code(
        db,
        first_name=user.first_name,
        course_code=primary_course_code,
        exclude_user_id=user.id,
    )
    await record_audit_event(
        db,
        category="users",
        action="users.student_code_regenerated",
        message="Código de acceso de alumno regenerado.",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        target_type="user",
        target_id=str(user.id),
    )
    await db.commit()
    reloaded = await _load_user_full(db, user.id)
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

    if (
        user.role == UserRole.SUPERADMIN
        and current_admin.role != UserRole.SUPERADMIN
    ):
        raise AuthorizationError(
            message="Solo un superadmin puede desactivar una cuenta superadmin.",
            error_code="SUPERADMIN_REQUIRED",
        )

    user.is_active = False
    await record_audit_event(
        db,
        category="users",
        action="users.deactivated",
        message=f"Cuenta desactivada (rol '{user.role.value}').",
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        target_type="user",
        target_id=str(user.id),
        details={"role": user.role.value},
    )
    await db.commit()
    return MessageResponse(message=f"Usuario '{user.full_name}' desactivado.")
