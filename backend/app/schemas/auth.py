"""Pydantic v2 schemas for real JWT authentication endpoints (HW-DEMO-01)."""

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.academic import UserRole

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_and_validate_email(value: str) -> str:
    """Normalize email to lowercase/trimmed and verify basic RFC-like structure."""
    normalized = value.strip().lower()
    if not EMAIL_PATTERN.match(normalized):
        raise ValueError("Formato de correo electrónico inválido.")
    return normalized


class AuthenticatedUserSchema(BaseModel):
    """Public profile of the currently authenticated user (zero password/DNI PII)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str | None = None
    first_name: str
    full_name: str
    role: UserRole
    is_active: bool
    school_grade: str | None = None
    student_access_code: str | None = None
    created_at: datetime


class LoginRequest(BaseModel):
    """Email + password login request (ADMIN, TEACHER, PARENT, or Teen STUDENT)."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return normalize_and_validate_email(value)


class StudentCodeLoginRequest(BaseModel):
    """Simplified student login request using course+name+number code (e.g. GET3-LUCAS-01)."""

    model_config = ConfigDict(extra="forbid")

    access_code: str = Field(..., min_length=3, max_length=40)

    @field_validator("access_code")
    @classmethod
    def _strip_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Introduce tu código de alumno.")
        return cleaned


class LoginResponse(BaseModel):
    """JWT Bearer access token and authenticated user summary."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: AuthenticatedUserSchema


class ChangePasswordRequest(BaseModel):
    """Authenticated user password rotation payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=4, max_length=128)


class MessageResponse(BaseModel):
    """Simple confirmation payload for mutations."""

    message: str
