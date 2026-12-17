"""Pydantic v2 schemas for ADMIN user management backoffice."""

import uuid
from datetime import date, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.academic import EnrollmentStatus, UserRole
from app.schemas.auth import normalize_and_validate_email


class UserCourseBriefSchema(BaseModel):
    """Lightweight course assignment/enrollment summary on an admin user row."""

    id: uuid.UUID
    code: str
    name: str
    level: str
    relation: Literal["teacher", "student"]
    enrollment_status: EnrollmentStatus | None = None
    summer_profile_id: uuid.UUID | None = None


class LinkedUserBriefSchema(BaseModel):
    """Summary of a linked parent or child user account."""

    id: uuid.UUID
    first_name: str
    full_name: str
    email: str | None = None
    student_access_code: str | None = None
    school_grade: str | None = None
    relationship_label: str | None = None


class CredentialsDeliverySchema(BaseModel):
    """Ephemeral credentials & email delivery status returned ONLY on user creation."""

    login_email: str | None = None
    initial_password: str | None = None
    password_auto_generated: bool = False
    student_access_code: str | None = None
    email_sent: bool = False
    delivery_channel: Literal[
        "smtp",
        "smtp_unconfigured",
        "no_recipient_email",
        "smtp_error",
        "disabled",
    ] = "no_recipient_email"
    recipient_email: str | None = None
    detail: str = ""
    shareable_message: str = ""


class InlineParentCredentialsSchema(BaseModel):
    """Ephemeral credentials & email status for a parent created inline with a student."""

    parent_id: uuid.UUID
    full_name: str
    email: str
    initial_password: str
    email_sent: bool = False
    delivery_channel: Literal[
        "smtp",
        "smtp_unconfigured",
        "no_recipient_email",
        "smtp_error",
        "disabled",
    ] = "no_recipient_email"
    detail: str = ""
    shareable_message: str = ""


class AdminUserSchema(BaseModel):
    """Admin-facing user record — NEVER exposes password_hash or plaintext DNI."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str | None = None
    first_name: str
    full_name: str
    role: UserRole
    is_active: bool
    birth_date: date | None = None
    school_grade: str | None = None
    student_access_code: str | None = None
    courses: list[UserCourseBriefSchema] = Field(default_factory=list)
    linked_parents: list[LinkedUserBriefSchema] = Field(default_factory=list)
    linked_children: list[LinkedUserBriefSchema] = Field(default_factory=list)
    generated_initial_password_hint: str | None = None
    credentials_delivery: CredentialsDeliverySchema | None = None
    inline_parent_credentials: InlineParentCredentialsSchema | None = None
    created_at: datetime
    updated_at: datetime


class InlineParentCreateSchema(BaseModel):
    """Optional inline parent creation payload when onboarding a student."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., min_length=3, max_length=255)
    relationship_label: str | None = Field(default=None, max_length=40)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return normalize_and_validate_email(value)

    @field_validator("first_name", "full_name")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @field_validator("relationship_label")
    @classmethod
    def _strip_optional_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StudentParentAssignmentSchema(BaseModel):
    """Optional parent link/creation attached during student onboarding."""

    model_config = ConfigDict(extra="forbid")

    existing_parent_id: uuid.UUID | None = None
    create_parent: InlineParentCreateSchema | None = None
    relationship_label: str | None = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def _validate_exactly_one(self) -> Self:
        if self.existing_parent_id is None and self.create_parent is None:
            raise ValueError(
                "Debes indicar un padre existente o los datos para crear uno nuevo."
            )
        if self.existing_parent_id is not None and self.create_parent is not None:
            raise ValueError(
                "Indica solo un padre existente o los datos de uno nuevo, no ambos."
            )
        return self


class AdminUserCreateRequest(BaseModel):
    """Create an institutional user (admin/teacher/student/parent)."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    dni: str | None = Field(
        default=None,
        min_length=4,
        max_length=64,
        description=(
            "DNI o contraseña inicial manual (mín. 4 caracteres). Si se omite en "
            "usuarios con correo, se genera una contraseña inicial automática."
        ),
    )
    role: UserRole
    birth_date: date | None = None
    school_grade: str | None = Field(default=None, max_length=60)
    student_access_code: str | None = Field(default=None, max_length=40)
    course_ids: list[uuid.UUID] = Field(default_factory=list)
    enrollment_status: EnrollmentStatus = EnrollmentStatus.ACTIVE
    summer_profile_id: uuid.UUID | None = None
    child_student_ids: list[uuid.UUID] = Field(default_factory=list)
    parent_ids: list[uuid.UUID] = Field(default_factory=list)
    parent_assignment: StudentParentAssignmentSchema | None = None
    send_welcome_email: bool = Field(
        default=True,
        description=(
            "Enviar automáticamente por correo el usuario y la contraseña inicial "
            "si la cuenta tiene correo electrónico asociado."
        ),
    )

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_and_validate_email(value)

    @field_validator("first_name", "full_name")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @field_validator("dni", "school_grade", "student_access_code")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def _validate_role_requirements(self) -> Self:
        if (
            self.role in (UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER)
            and not self.email
        ):
            raise ValueError(
                "El correo electrónico es obligatorio para docentes y administradores."
            )
        if self.role == UserRole.PARENT and not self.email:
            raise ValueError(
                "El correo electrónico es obligatorio para las cuentas de padres."
            )
        return self


class AdminUserUpdateRequest(BaseModel):
    """Partial update for an institutional user account by ADMIN."""

    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None
    birth_date: date | None = None
    school_grade: str | None = Field(default=None, max_length=60)
    student_access_code: str | None = Field(default=None, max_length=40)
    reset_password: str | None = Field(
        default=None,
        min_length=4,
        max_length=128,
        description="Nueva contraseña opcional.",
    )
    course_ids: list[uuid.UUID] | None = None
    enrollment_status: EnrollmentStatus | None = None
    summer_profile_id: uuid.UUID | None = None
    child_student_ids: list[uuid.UUID] | None = None
    parent_ids: list[uuid.UUID] | None = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_and_validate_email(value)

    @field_validator("first_name", "full_name", "reset_password")
    @classmethod
    def _strip_optional_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @field_validator("school_grade", "student_access_code")
    @classmethod
    def _strip_optional_nullable(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
