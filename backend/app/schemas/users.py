"""Pydantic v2 schemas for ADMIN user management backoffice (HW-DEMO-01)."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.academic import UserRole
from app.schemas.auth import normalize_and_validate_email


class UserCourseBriefSchema(BaseModel):
    """Lightweight course assignment/enrollment summary on an admin user row."""

    id: uuid.UUID
    code: str
    name: str
    level: str
    relation: Literal["teacher", "student"]


class AdminUserSchema(BaseModel):
    """Admin-facing user record — NEVER exposes password_hash or plaintext DNI."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    first_name: str
    full_name: str
    role: UserRole
    is_active: bool
    birth_date: date | None = None
    courses: list[UserCourseBriefSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AdminUserCreateRequest(BaseModel):
    """Create a user whose initial password is their DNI (hashed immediately)."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., min_length=3, max_length=255)
    dni: str = Field(
        ...,
        min_length=4,
        max_length=64,
        description=(
            "DNI del usuario empleado como contraseña inicial "
            "(se almacena únicamente como hash scrypt)."
        ),
    )
    role: UserRole
    birth_date: date | None = None
    course_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return normalize_and_validate_email(value)

    @field_validator("first_name", "full_name", "dni")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned


class AdminUserUpdateRequest(BaseModel):
    """Partial update for an institutional user account by ADMIN."""

    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None
    birth_date: date | None = None
    reset_password: str | None = Field(
        default=None,
        min_length=4,
        max_length=128,
        description="Nueva contraseña opcional (p. ej. restablecer al DNI).",
    )
    course_ids: list[uuid.UUID] | None = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_and_validate_email(value)

    @field_validator("first_name", "full_name", "reset_password")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned
