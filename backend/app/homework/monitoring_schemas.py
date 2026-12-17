"""Pydantic v2 schemas for teacher monitoring, Mirror View, alerts & family reports."""

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.homework.models import (
    FamilySummaryStatus,
    HomeworkPackKind,
    HomeworkPackStatus,
    TeacherAlertSeverity,
    TeacherAlertType,
)
from app.homework.student_schemas import FridayQuizResultSchema
from app.models.academic import LearningBand


class TeacherAlertSchema(BaseModel):
    """Serialized individual or group pedagogical alert for ADMIN / TEACHER."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course_id: uuid.UUID
    weekly_log_id: uuid.UUID
    student_id: uuid.UUID | None = None
    student_first_name: str | None = None
    curriculum_item_id: uuid.UUID | None = None
    curriculum_item_code: str | None = None
    alert_type: TeacherAlertType
    severity: TeacherAlertSeverity
    message: str
    payload_json: dict[str, Any] = Field(default_factory=dict)
    resolved_at: datetime | None = None
    resolved_by: uuid.UUID | None = None
    created_at: datetime


class DashboardDayCellSchema(BaseModel):
    """Single Mon-Fri day cell inside the course homework dashboard matrix."""

    day_index: int = Field(..., ge=1, le=5)
    target_date: date
    pack_id: uuid.UUID | None = None
    pack_type: HomeworkPackKind
    status: HomeworkPackStatus | Literal["not_generated"]
    completed_at: datetime | None = None


class CourseDashboardStudentRowSchema(BaseModel):
    """One student row in the private teacher weekly course dashboard."""

    student_id: uuid.UUID
    first_name: str
    full_name: str
    learning_band: LearningBand
    current_streak: int = Field(default=0, ge=0)
    total_stars: int = Field(default=0, ge=0)
    days_practiced: int = Field(default=0, ge=0, le=5)
    friday_quiz_score: float | None = Field(default=None, ge=0.0, le=100.0)
    active_alerts_count: int = Field(default=0, ge=0)
    has_weekly_token: bool = False
    days: list[DashboardDayCellSchema] = Field(default_factory=list)


class CourseHomeworkDashboardResponse(BaseModel):
    """Weekly course matrix (student x Mon-Fri + Quiz + private bands + alerts)."""

    course_id: uuid.UUID
    course_code: str
    course_name: str
    weekly_log_id: uuid.UUID
    week_start_date: date
    students: list[CourseDashboardStudentRowSchema] = Field(default_factory=list)
    alerts: list[TeacherAlertSchema] = Field(default_factory=list)


class MirrorAttemptSchema(BaseModel):
    """Auditable attempt entry displayed inside the teacher Mirror View."""

    id: uuid.UUID
    exercise_id: str
    curriculum_item_id: uuid.UUID | None = None
    student_answer_json: dict[str, Any] = Field(default_factory=dict)
    is_correct: bool
    attempt_number: int = Field(..., ge=1, le=2)
    response_time_ms: int = Field(..., ge=0)
    created_at: datetime


class MirrorPackSchema(BaseModel):
    """Complete pack with full internal exercises (hints & keys) and attempts."""

    id: uuid.UUID
    pack_type: HomeworkPackKind
    day_index: int = Field(..., ge=1, le=5)
    target_date: date
    band_snapshot: LearningBand
    pack_title: str
    estimated_minutes: int
    status: HomeworkPackStatus
    completed_at: datetime | None = None
    prompt_version: str | None = None
    model_used: str | None = None
    exercises_json: list[dict[str, Any]] = Field(default_factory=list)
    friday_quiz_result: FridayQuizResultSchema | None = None
    attempts: list[MirrorAttemptSchema] = Field(default_factory=list)


class MirrorConceptMasterySchema(BaseModel):
    """Single SRS mastery row for a student inside the teacher Mirror View."""

    curriculum_item_id: uuid.UUID
    curriculum_item_code: str
    curriculum_item_title: str
    mastery_score: float = Field(..., ge=0.0, le=100.0)
    status_color: Literal["red", "amber", "green"]
    consecutive_correct: int = Field(..., ge=0)
    total_attempts: int = Field(..., ge=0)
    total_errors: int = Field(..., ge=0)
    interval_days: int = Field(..., ge=1)
    next_review_at: datetime
    last_practiced_at: datetime | None = None


class StudentMirrorViewResponse(BaseModel):
    """Full teacher Mirror View: packs, exercises, attempts, and SRS mastery."""

    course_id: uuid.UUID
    weekly_log_id: uuid.UUID
    week_start_date: date
    student_id: uuid.UUID
    first_name: str
    full_name: str
    learning_band: LearningBand
    current_streak: int = Field(default=0, ge=0)
    longest_streak: int = Field(default=0, ge=0)
    total_stars: int = Field(default=0, ge=0)
    badges: list[str] = Field(default_factory=list)
    packs: list[MirrorPackSchema] = Field(default_factory=list)
    srs_mastery: list[MirrorConceptMasterySchema] = Field(default_factory=list)


class FamilySummaryBlocksSchema(BaseModel):
    """4 warm Spanish text blocks shared with parents."""

    model_config = ConfigDict(extra="forbid")

    what_we_worked_on: str = Field(..., min_length=10, max_length=600)
    effort_and_consistency: str = Field(..., min_length=10, max_length=600)
    strengths_and_next_steps: str = Field(..., min_length=10, max_length=600)
    home_tip_2min: str = Field(..., min_length=10, max_length=600)


class WeeklyFamilySummaryTeacherSchema(BaseModel):
    """Teacher-facing weekly family summary preserving immutable AI original."""

    id: uuid.UUID
    student_id: uuid.UUID
    student_first_name: str
    student_full_name: str
    parent_emails: list[str] = Field(default_factory=list)
    weekly_log_id: uuid.UUID
    week_start_date: date
    status: FamilySummaryStatus
    summary_json: FamilySummaryBlocksSchema
    teacher_edited_json: FamilySummaryBlocksSchema | None = None
    effective_summary: FamilySummaryBlocksSchema
    prompt_version: str | None = None
    model_used: str | None = None
    sent_at: datetime | None = None
    opened_at: datetime | None = None
    open_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class WeeklyFamilySummaryUpdateRequest(BaseModel):
    """Teacher edit/approval request; never mutates immutable summary_json."""

    model_config = ConfigDict(extra="forbid")

    teacher_edited_json: FamilySummaryBlocksSchema | None = None
    status: Literal["draft", "approved"] | None = None


class WeeklyFamilySummarySendRequest(BaseModel):
    """Optional email recipient when dispatching a family summary."""

    model_config = ConfigDict(extra="forbid")

    recipient_email: str | None = Field(
        default=None,
        max_length=255,
        description="Optional parent/guardian email for SMTP delivery",
    )


class WeeklyFamilySummarySendResponse(BaseModel):
    """Delivery outcome with public /family-report/{token} link & WhatsApp text."""

    summary: WeeklyFamilySummaryTeacherSchema
    share_token: str
    share_url: str
    whatsapp_text: str
    email_sent: bool
    delivery_channel: str
    delivery_detail: str


class PublicFamilyReportResponse(BaseModel):
    """Zero-PII public mobile parent report — NEVER exposes learning_band or surname."""

    model_config = ConfigDict(extra="forbid")

    student_first_name: str
    level_name: str
    course_name: str
    week_label: str
    week_start_date: date
    days_practiced: int = Field(..., ge=0, le=5)
    total_minutes: int = Field(..., ge=0)
    current_streak: int = Field(..., ge=0)
    friday_quiz_score: float | None = Field(default=None, ge=0.0, le=100.0)
    summary: FamilySummaryBlocksSchema
    opened_at: datetime
    open_count: int = Field(..., ge=1)


class StudentWeeklyLinkResponse(BaseModel):
    """Issued or rotated real weekly magic-link response for a student."""

    course_id: uuid.UUID
    student_id: uuid.UUID
    weekly_log_id: uuid.UUID
    token: str
    share_url: str
    expires_at: datetime


class TeacherHomeworkPackItemSchema(BaseModel):
    """Full generated HomeworkPack exposed to ADMIN / assigned TEACHER for review & edit."""

    id: uuid.UUID
    student_id: uuid.UUID
    student_first_name: str
    student_full_name: str
    weekly_log_id: uuid.UUID | None = None
    course_id: uuid.UUID | None = None
    pack_type: HomeworkPackKind
    day_index: int = Field(..., ge=1, le=30)
    target_date: date
    band_snapshot: LearningBand
    pack_title: str
    estimated_minutes: int
    status: HomeworkPackStatus
    completed_at: datetime | None = None
    prompt_version: str | None = None
    model_used: str | None = None
    exercises_json: list[dict[str, Any]] = Field(default_factory=list)
    attempts_count: int = Field(default=0, ge=0)
    updated_at: datetime


class CourseGeneratedPacksResponse(BaseModel):
    """All generated HomeworkPacks for a course week for teacher review & editing."""

    course_id: uuid.UUID
    course_code: str
    course_name: str
    weekly_log_id: uuid.UUID
    week_start_date: date
    packs: list[TeacherHomeworkPackItemSchema] = Field(default_factory=list)


class HomeworkPackUpdateRequest(BaseModel):
    """Teacher edit request updating a generated pack's title, time, and exercises."""

    model_config = ConfigDict(extra="forbid")

    pack_title: str | None = Field(default=None, min_length=1, max_length=250)
    estimated_minutes: int | None = Field(default=None, gt=0, le=120)
    exercises: list[dict[str, Any]] = Field(
        ...,
        min_length=1,
        max_length=15,
        description="Validated list of closed-archetype exercises (ExerciseUnion)",
    )
    apply_to_matching_band: bool = Field(
        default=False,
        description=(
            "When True, propagates the same edited exercises to sibling packs in the "
            "same weekly_log, day_index, and band_snapshot that have not been started."
        ),
    )


class HomeworkPackUpdateResponse(BaseModel):
    """Result of updating a generated HomeworkPack (optionally synced to band)."""

    pack: TeacherHomeworkPackItemSchema
    updated_pack_ids: list[uuid.UUID] = Field(default_factory=list)
    skipped_started_pack_ids: list[uuid.UUID] = Field(default_factory=list)
