"""Real JWT authentication endpoints (/api/v1/auth/*) for HW-DEMO-01."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import AuthenticationError, BadRequestError
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.academic import User
from app.schemas.auth import (
    AuthenticatedUserSchema,
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
)

router = APIRouter()


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user with email and password (initial DNI)",
    description=(
        "Verify email and scrypt-hashed password against persisted User accounts "
        "and issue a zero-PII HS256 JWT Bearer access token."
    ),
)
async def login(
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> LoginResponse:
    """Authenticate an active user and return a signed JWT access token."""
    stmt = select(User).where(func.lower(User.email) == payload.email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise AuthenticationError(
            message="Correo electrónico o contraseña incorrectos.",
            error_code="INVALID_CREDENTIALS",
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
    await db.commit()
    return MessageResponse(message="Contraseña actualizada correctamente.")
