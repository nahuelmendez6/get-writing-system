"""Pydantic v2 schemas for the authenticated Parent / Family Portal.

Strictly omits private pedagogical fields such as learning_band.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.homework.monitoring_schemas import FamilySummaryBlocksSchema
from app.models.academic import EnrollmentStatus


class ParentChildCourseSchema(BaseModel):
    """Course enrollment overview shown to a parent (zero learning_band)."""

    course_id: uuid.UUID
    course_code: str
    course_name: str
    level: str
    academic_period: str
    enrollment_status: EnrollmentStatus


class ParentChildSummarySchema(BaseModel):
    """Linked child card shown in the Parent Portal (strictly zero learning_band)."""

    student_id: uuid.UUID
    first_name: str
    full_name: str
    school_grade: str | None = None
    student_access_code: str | None = None
    relationship_label: str | None = None
    courses: list[ParentChildCourseSchema] = Field(default_factory=list)
    current_streak: int = Field(default=0, ge=0)
    longest_streak: int = Field(default=0, ge=0)
    total_stars: int = Field(default=0, ge=0)
    badges: list[str] = Field(default_factory=list)
    has_active_homework: bool = False


class ParentFamilySummaryItemSchema(BaseModel):
    """Weekly family summary visible inside the Parent Portal."""

    id: uuid.UUID
    student_id: uuid.UUID
    course_name: str
    week_start_date: date
    week_label: str
    summary: FamilySummaryBlocksSchema
    sent_at: datetime | None = None
    created_at: datetime
