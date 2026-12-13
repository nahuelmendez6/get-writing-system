"""Real JWT authentication endpoints (/api/v1/auth/*) for HW-DEMO-01."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.config import settings
from app.core.database import get_db_session
from app.core.exceptions import (
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    is_admin_role,
    verify_password,
)
from app.core.student_code import (
    email_login_rate_limiter,
    normalize_student_access_code,
    student_login_rate_limiter,
)
from app.models.academic import User, UserRole
from app.models.audit import AuditLogLevel
from app.schemas.auth import (
    AuthenticatedUserSchema,
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    StudentCodeLoginRequest,
)

router = APIRouter()


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user with email and password",
    description=(
        "Verify email and scrypt-hashed password against persisted User accounts "
        "(ADMIN, TEACHER, PARENT, or Teen STUDENT with email) and issue a zero-PII "
        "HS256 JWT Bearer access token."
    ),
)
async def login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> LoginResponse:
    """Authenticate an active user and return a signed JWT access token."""
    client_ip = request.client.host if request.client else "unknown"
    if not email_login_rate_limiter.check_and_record(client_ip):
        await record_audit_event(
            db,
            category="auth",
            action="auth.login_rate_limited",
            message="Bloqueo temporal por exceso de intentos de inicio de sesión.",
            level=AuditLogLevel.WARNING,
            ip_address=client_ip,
            commit=True,
        )
        raise RateLimitError(
            message=(
                "Demasiados intentos de acceso. Espera unos minutos e inténtalo "
                "de nuevo."
            ),
        )

    stmt = select(User).where(
        User.email.is_not(None),
        func.lower(User.email) == payload.email,
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        await record_audit_event(
            db,
            category="auth",
            action="auth.login_failed",
            message=(
                "Intento fallido de inicio de sesión por credenciales inválidas "
                "o cuenta inactiva."
            ),
            level=AuditLogLevel.WARNING,
            actor_user_id=user.id if user is not None else None,
            actor_role=user.role.value if user is not None else None,
            ip_address=client_ip,
            details={"account_found": user is not None},
            commit=True,
        )
        raise AuthenticationError(
            message="Correo electrónico o contraseña incorrectos.",
            error_code="INVALID_CREDENTIALS",
        )

    expires_delta: timedelta | None = None
    if user.role == UserRole.SUPERADMIN:
        expires_delta = timedelta(
            minutes=settings.SUPERADMIN_ACCESS_TOKEN_EXPIRE_MINUTES
        )

    if is_admin_role(user.role):
        await record_audit_event(
            db,
            category="auth",
            action="auth.login_success",
            message=f"Inicio de sesión administrativo ({user.role.value}).",
            level=AuditLogLevel.INFO,
            actor_user_id=user.id,
            actor_role=user.role.value,
            ip_address=client_ip,
            commit=True,
        )

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        expires_delta=expires_delta,
    )
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=AuthenticatedUserSchema.model_validate(user),
    )


@router.post(
    "/student-login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate student with simplified access code (e.g. GET3-LUCAS-01)",
    description=(
        "Verify a student's unique access code with IP rate limiting and issue a "
        "zero-PII HS256 JWT Bearer access token."
    ),
)
async def student_login(
    payload: StudentCodeLoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> LoginResponse:
    """Authenticate an active STUDENT using their simplified access code."""
    client_ip = request.client.host if request.client else "unknown"
    if not student_login_rate_limiter.check_and_record(client_ip):
        raise RateLimitError(
            message=(
                "Demasiados intentos de acceso. Espera unos minutos e inténtalo "
                "de nuevo."
            ),
        )

    normalized = normalize_student_access_code(payload.access_code)
    if not normalized:
        raise AuthenticationError(
            message="Código de alumno no válido.",
            error_code="INVALID_STUDENT_CODE",
        )

    stmt = select(User).where(
        User.role == UserRole.STUDENT,
        User.student_access_code.is_not(None),
        func.upper(User.student_access_code) == normalized,
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise AuthenticationError(
            message="Código de alumno incorrecto o cuenta inactiva.",
            error_code="INVALID_STUDENT_CODE",
        )

    access_token = create_access_token(user_id=user.id, role=user.role)
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=AuthenticatedUserSchema.model_validate(user),
    )


@router.get(
    "/me",
    response_model=AuthenticatedUserSchema,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated user profile",
    description="Return the active user profile resolved from the Bearer JWT.",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> AuthenticatedUserSchema:
    """Return the currently authenticated user's profile."""
    return AuthenticatedUserSchema.model_validate(current_user)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change authenticated user's password",
    description=(
        "Validate the current password and store the new password hashed with scrypt."
    ),
)
async def change_password(
    payload: ChangePasswordRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> MessageResponse:
    """Rotate the authenticated user's password after checking the current one."""
    if not verify_password(payload.current_password, current_user.password_hash):
        raise BadRequestError(
            message="La contraseña actual es incorrecta.",
            error_code="INVALID_CURRENT_PASSWORD",
        )

    current_user.password_hash = hash_password(payload.new_password)
    await record_audit_event(
        db,
        category="auth",
        action="auth.password_changed",
        message=(
            f"Cambio de contraseña completado por usuario ({current_user.role.value})."
        ),
        level=AuditLogLevel.INFO,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        target_type="user",
        target_id=str(current_user.id),
    )
    await db.commit()
    return MessageResponse(message="Contraseña actualizada correctamente.")
