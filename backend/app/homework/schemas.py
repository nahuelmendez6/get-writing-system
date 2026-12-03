import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.homework.models import CurriculumItemType, UnitType, WeeklyLogStatus
from app.models.academic import EnrollmentStatus, LearningBand


class HomeworkModuleHealthResponse(BaseModel):
    """Health response confirming the isolated homework router is mounted."""

    module: str = Field(default="homework", description="Module identifier")
    status: str = Field(..., description="Operational status of the module")
    version: str = Field(..., description="Application version")
    timestamp: datetime = Field(..., description="UTC timestamp of health check")


class CurriculumItemSchema(BaseModel):
    """Serialized representation of a CurriculumItem."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    unit_id: uuid.UUID
    code: str
    title: str
    item_type: CurriculumItemType
    target_content: dict[str, Any]
    common_traps: list[Any]
    scaffolding_rules: dict[str, Any]
    few_shot_examples: list[Any]
    recycles_item_codes: list[str]
    sort_order: int
    version: int
    created_at: datetime
    updated_at: datetime


class CurriculumUnitSchema(BaseModel):
    """Serialized representation of a CurriculumUnit with ordered items."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    profile_id: uuid.UUID
    code: str
    title: str
    unit_type: UnitType
    term: int = Field(..., ge=1, le=3)
    sort_order: int
    paired_unit_code: str | None = None
    items: list[CurriculumItemSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CurriculumProfileSchema(BaseModel):
    """Serialized representation of a multi-level CurriculumProfile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    age_min: int = Field(..., ge=3)
    age_max: int = Field(..., ge=3)
    cefr_level: str
    session_minutes_target: int = Field(..., gt=0)
    exercises_per_daily_pack: int = Field(..., gt=0)
    exercises_per_friday_quiz: int = Field(..., gt=0)
    allowed_archetypes: list[str] = Field(default_factory=list)
    band_defaults: dict[str, Any] = Field(default_factory=dict)
    tone_guidelines: str = ""
    units: list[CurriculumUnitSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class WeeklyClassLogSchema(BaseModel):
    """Serialized representation of a teacher's WeeklyClassLog."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course_id: uuid.UUID
    teacher_id: uuid.UUID
    week_start_date: date
    curriculum_item_ids: list[uuid.UUID] = Field(default_factory=list)
    teacher_notes: str | None = None
    status: WeeklyLogStatus
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CourseEnrollmentPublicSchema(BaseModel):
    """Public/student-safe enrollment schema — NEVER exposes learning_band."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course_id: uuid.UUID
    student_id: uuid.UUID
    status: EnrollmentStatus
    created_at: datetime
    updated_at: datetime


class CourseEnrollmentTeacherSchema(CourseEnrollmentPublicSchema):
    """Private teacher/admin enrollment schema exposing learning_band."""

    learning_band: LearningBand
