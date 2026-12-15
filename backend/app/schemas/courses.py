"""Pydantic v2 schemas for academic course and enrollment management (HW-DEMO-01)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.academic import EnrollmentStatus


class CourseTeacherBriefSchema(BaseModel):
    """Assigned teacher summary on a course card."""

    id: uuid.UUID
    first_name: str
    full_name: str
    email: str | None = None


class CourseStudentBriefSchema(BaseModel):
    """Enrolled student summary (strictly zero learning_band exposure here)."""

    id: uuid.UUID
    first_name: str
    full_name: str
    email: str | None = None
    student_access_code: str | None = None
    school_grade: str | None = None
    status: EnrollmentStatus
    summer_profile_id: uuid.UUID | None = None


class CourseSummarySchema(BaseModel):
    """Course overview with curriculum profile, teachers, and student count."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    level: str
    academic_period: str
    is_active: bool
    curriculum_profile_id: uuid.UUID | None = None
    curriculum_profile_code: str | None = None
    curriculum_profile_name: str | None = None
    teachers: list[CourseTeacherBriefSchema] = Field(default_factory=list)
    students: list[CourseStudentBriefSchema] = Field(default_factory=list)
    student_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class CourseCreateRequest(BaseModel):
    """ADMIN payload to create a new academic course."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)
    level: str = Field(..., min_length=2, max_length=20)
    academic_period: str = Field(default="2026-2027", min_length=2, max_length=50)
    curriculum_profile_id: uuid.UUID | None = None
    teacher_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("code", "name", "level", "academic_period")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned


class CourseUpdateRequest(BaseModel):
    """ADMIN payload to update an academic course (status, profile, metadata)."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=150)
    level: str | None = Field(default=None, min_length=2, max_length=20)
    academic_period: str | None = Field(default=None, min_length=2, max_length=50)
    curriculum_profile_id: uuid.UUID | None = None
    is_active: bool | None = None

    @field_validator("name", "level", "academic_period")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned


class CourseTeacherAssignRequest(BaseModel):
    """ADMIN payload to assign a teacher to a course."""

    model_config = ConfigDict(extra="forbid")

    teacher_id: uuid.UUID


class CourseEnrollmentCreateRequest(BaseModel):
    """ADMIN/TEACHER payload to enroll a student in a course (default learning_band='core')."""

    model_config = ConfigDict(extra="forbid")

    student_id: uuid.UUID
    status: EnrollmentStatus = EnrollmentStatus.ACTIVE
    summer_profile_id: uuid.UUID | None = None


class CourseEnrollmentUpdateRequest(BaseModel):
    """ADMIN/TEACHER payload to update enrollment status or summer review level."""

    model_config = ConfigDict(extra="forbid")

    status: EnrollmentStatus | None = None
    summer_profile_id: uuid.UUID | None = None
