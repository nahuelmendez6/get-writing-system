import uuid
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.models import BaseModel

if TYPE_CHECKING:
    from app.homework.models import CurriculumProfile, WeeklyClassLog


class UserRole(StrEnum):
    """Supported institutional user roles."""

    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"


class EnrollmentStatus(StrEnum):
    """Lifecycle states for a student's course enrollment."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    COMPLETED = "completed"


class LearningBand(StrEnum):
    """Private pedagogical learning band (strictly ADMIN / assigned TEACHER only)."""

    SUPPORT = "support"
    CORE = "core"
    PLUS = "plus"


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


class User(BaseModel):
    """Shared institutional user account entity."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'teacher', 'student')",
            name="ck_users_role_valid",
        ),
    )

    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    guardian_consent_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )

    teaching_assignments: Mapped[list["CourseTeacher"]] = relationship(
        "CourseTeacher",
        back_populates="teacher",
        cascade="all, delete-orphan",
    )
    enrollments: Mapped[list["CourseEnrollment"]] = relationship(
        "CourseEnrollment",
        back_populates="student",
        cascade="all, delete-orphan",
    )
    weekly_class_logs: Mapped[list["WeeklyClassLog"]] = relationship(
        "WeeklyClassLog",
        back_populates="teacher",
    )


class Course(BaseModel):
    """Shared academic course entity with optional link to a CurriculumProfile."""

    __tablename__ = "courses"

    code: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    academic_period: Mapped[str] = mapped_column(
        String(50), nullable=False, default="2026-2027"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_send_family_summary: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )
    curriculum_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    curriculum_profile: Mapped["CurriculumProfile | None"] = relationship(
        "CurriculumProfile",
        back_populates="courses",
    )
    teachers: Mapped[list["CourseTeacher"]] = relationship(
        "CourseTeacher",
        back_populates="course",
        cascade="all, delete-orphan",
    )
    enrollments: Mapped[list["CourseEnrollment"]] = relationship(
        "CourseEnrollment",
        back_populates="course",
        cascade="all, delete-orphan",
    )
    weekly_class_logs: Mapped[list["WeeklyClassLog"]] = relationship(
        "WeeklyClassLog",
        back_populates="course",
        cascade="all, delete-orphan",
    )


class CourseTeacher(BaseModel):
    """Association between an academic course and an assigned teacher."""

    __tablename__ = "course_teachers"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "teacher_id",
            name="uq_course_teachers_course_teacher",
        ),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    course: Mapped["Course"] = relationship("Course", back_populates="teachers")
    teacher: Mapped["User"] = relationship(
        "User", back_populates="teaching_assignments"
    )


class CourseEnrollment(BaseModel):
    """Student enrollment in a course, including private pedagogical learning_band."""

    __tablename__ = "course_enrollments"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "student_id",
            name="uq_course_enrollments_course_student",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'completed')",
            name="ck_course_enrollments_status_valid",
        ),
        CheckConstraint(
            "learning_band IN ('support', 'core', 'plus')",
            name="ck_course_enrollments_learning_band_valid",
        ),
        Index("ix_course_enrollments_course_status", "course_id", "status"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[EnrollmentStatus] = mapped_column(
        Enum(
            EnrollmentStatus,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=EnrollmentStatus.ACTIVE,
        server_default=EnrollmentStatus.ACTIVE.value,
        nullable=False,
        index=True,
    )
    learning_band: Mapped[LearningBand] = mapped_column(
        Enum(
            LearningBand,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=LearningBand.CORE,
        server_default=LearningBand.CORE.value,
        nullable=False,
    )

    course: Mapped["Course"] = relationship("Course", back_populates="enrollments")
    student: Mapped["User"] = relationship("User", back_populates="enrollments")
