import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.models import Base, BaseModel, TimestampMixin
from app.models.academic import LearningBand

if TYPE_CHECKING:
    from app.models.academic import Course, User


class UnitType(StrEnum):
    """Classification of curricular units across Get Idiomas levels."""

    BOOK = "book"
    BRIDGING = "bridging"
    PHONICS = "phonics"
    FESTIVITY = "festivity"
    SUMMER_REVIEW = "summer_review"


class SeasonalPeriodType(StrEnum):
    """Canonical seasonal festivity & vacation slugs (custom lowercase slugs also supported)."""

    HALLOWEEN = "halloween"
    BONFIRE_NIGHT = "bonfire_night"
    THANKSGIVING = "thanksgiving"
    CHRISTMAS = "christmas"
    NEW_YEAR = "new_year"
    CHINESE_NEW_YEAR = "chinese_new_year"
    VALENTINES = "valentines"
    CARNIVAL = "carnival"
    ST_PATRICKS = "st_patricks"
    EASTER = "easter"
    APRIL_FOOLS = "april_fools"
    WORLD_BOOK_DAY = "world_book_day"
    EARTH_DAY = "earth_day"
    MOTHERS_DAY = "mothers_day"
    FATHERS_DAY = "fathers_day"
    END_OF_YEAR = "end_of_year"
    SUMMER = "summer"


class CurriculumItemType(StrEnum):
    """Pedagogical category of an individual curricular item."""

    VOCABULARY = "vocabulary"
    GRAMMAR = "grammar"
    PHONICS = "phonics"
    BRIDGING = "bridging"
    READING_WRITING = "reading_writing"
    LISTENING = "listening"


class WeeklyLogStatus(StrEnum):
    """Lifecycle states of a teacher's weekly class log."""

    DRAFT = "draft"
    PUBLISHED = "published"


class HomeworkPackKind(StrEnum):
    """Persisted pack kind covering daily, Friday quiz, phonics, reinforcement, festivity & summer."""

    DAILY = "daily"
    FRIDAY_QUIZ = "friday_quiz"
    PHONICS = "phonics"
    REINFORCEMENT = "reinforcement"
    FESTIVITY = "festivity"
    SUMMER_REVIEW = "summer_review"


class HomeworkPackStatus(StrEnum):
    """Lifecycle states for a generated student HomeworkPack."""

    PENDING = "pending"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class TeacherAlertType(StrEnum):
    """Automated pedagogical alert categories for teachers (HW-BE-06)."""

    INACTIVE_STUDENT = "inactive_student"
    HIGH_ERROR_STUDENT = "high_error_student"
    HIGH_ERROR_GROUP = "high_error_group"


class TeacherAlertSeverity(StrEnum):
    """Severity tiers for teacher homework alerts."""

    WARNING = "warning"
    HIGH = "high"


class FamilySummaryStatus(StrEnum):
    """Review and delivery lifecycle for weekly family summaries."""

    DRAFT = "draft"
    APPROVED = "approved"
    SENT = "sent"


class CurriculumIngestionMode(StrEnum):
    """Ingestion mode: create a new profile or update an existing one."""

    CREATE = "create"
    UPDATE = "update"


class CurriculumIngestionStatus(StrEnum):
    """Lifecycle states for an async curriculum ingestion job (HW-BE-07)."""

    QUEUED = "queued"
    PROCESSING = "processing"
    READY_FOR_REVIEW = "ready_for_review"
    PUBLISHED = "published"
    FAILED = "failed"


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


class CurriculumProfile(BaseModel):
    """Multi-level curriculum profile (e.g., GET_1..GET_6, Teens)."""

    __tablename__ = "curriculum_profiles"
    __table_args__ = (
        CheckConstraint(
            "age_min >= 3 AND age_max >= age_min",
            name="ck_curriculum_profiles_age_range",
        ),
        CheckConstraint(
            "session_minutes_target > 0",
            name="ck_curriculum_profiles_session_minutes",
        ),
        CheckConstraint(
            "exercises_per_daily_pack > 0 AND exercises_per_friday_quiz > 0",
            name="ck_curriculum_profiles_exercise_counts",
        ),
        CheckConstraint(
            "hint_language IN ('es', 'en', 'bilingual')",
            name="ck_curriculum_profiles_hint_language_valid",
        ),
    )

    code: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    age_min: Mapped[int] = mapped_column(Integer, nullable=False)
    age_max: Mapped[int] = mapped_column(Integer, nullable=False)
    cefr_level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    hint_language: Mapped[str] = mapped_column(
        String(20),
        default="es",
        server_default="es",
        nullable=False,
    )
    session_minutes_target: Mapped[int] = mapped_column(
        Integer, default=10, nullable=False
    )
    exercises_per_daily_pack: Mapped[int] = mapped_column(
        Integer, default=7, nullable=False
    )
    exercises_per_friday_quiz: Mapped[int] = mapped_column(
        Integer, default=10, nullable=False
    )
    allowed_archetypes: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    band_defaults: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    tone_guidelines: Mapped[str] = mapped_column(Text, default="", nullable=False)

    units: Mapped[list["CurriculumUnit"]] = relationship(
        "CurriculumUnit",
        back_populates="profile",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="(CurriculumUnit.term, CurriculumUnit.sort_order)",
    )
    courses: Mapped[list["Course"]] = relationship(
        "Course",
        back_populates="curriculum_profile",
    )


class CurriculumUnit(BaseModel):
    """Curricular unit (booklet, bridging, phonics, festivity, or summer review)."""

    __tablename__ = "curriculum_units"
    __table_args__ = (
        CheckConstraint(
            "unit_type IN ('book', 'bridging', 'phonics', 'festivity', 'summer_review')",
            name="ck_curriculum_units_unit_type_valid",
        ),
        CheckConstraint(
            "term >= 1 AND term <= 4",
            name="ck_curriculum_units_term_range",
        ),
        CheckConstraint(
            "season_tag IS NULL OR (length(trim(season_tag)) >= 2 AND season_tag = lower(season_tag))",
            name="ck_curriculum_units_season_tag_valid",
        ),
        Index(
            "ix_curriculum_units_profile_term_order",
            "profile_id",
            "term",
            "sort_order",
        ),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_type: Mapped[UnitType] = mapped_column(
        Enum(
            UnitType,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    term: Mapped[int] = mapped_column(Integer, nullable=False)
    season_tag: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    paired_unit_code: Mapped[str | None] = mapped_column(String(50), nullable=True)

    profile: Mapped["CurriculumProfile"] = relationship(
        "CurriculumProfile",
        back_populates="units",
    )
    items: Mapped[list["CurriculumItem"]] = relationship(
        "CurriculumItem",
        back_populates="unit",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="CurriculumItem.sort_order",
    )


class CurriculumItem(BaseModel):
    """Atomic teachable skill/concept with pedagogical traps, scaffolding, and SRS."""

    __tablename__ = "curriculum_items"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('vocabulary', 'grammar', 'phonics', 'bridging', "
            "'reading_writing', 'listening')",
            name="ck_curriculum_items_item_type_valid",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_curriculum_items_version_positive",
        ),
        Index("ix_curriculum_items_unit_order", "unit_id", "sort_order"),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_units.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    item_type: Mapped[CurriculumItemType] = mapped_column(
        Enum(
            CurriculumItemType,
            native_enum=False,
            length=30,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    target_content: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    common_traps: Mapped[list[Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    scaffolding_rules: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    few_shot_examples: Mapped[list[Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    recycles_item_codes: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    unit: Mapped["CurriculumUnit"] = relationship(
        "CurriculumUnit",
        back_populates="items",
    )
    weekly_log_links: Mapped[list["WeeklyLogItem"]] = relationship(
        "WeeklyLogItem",
        back_populates="curriculum_item",
    )


class WeeklyClassLog(BaseModel):
    """Teacher's weekly log of curricular items covered in class for a course."""

    __tablename__ = "weekly_class_logs"
    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "week_start_date",
            name="uq_weekly_class_logs_course_week",
        ),
        CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_weekly_class_logs_status_valid",
        ),
        Index("ix_weekly_class_logs_course_status", "course_id", "status"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    week_start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    teacher_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[WeeklyLogStatus] = mapped_column(
        Enum(
            WeeklyLogStatus,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=WeeklyLogStatus.DRAFT,
        server_default=WeeklyLogStatus.DRAFT.value,
        nullable=False,
        index=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    published_days_json: Mapped[list[int]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        server_default="[]",
        nullable=False,
    )
    day_notes_json: Mapped[dict[str, str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        server_default="{}",
        nullable=False,
    )

    course: Mapped["Course"] = relationship(
        "Course",
        back_populates="weekly_class_logs",
    )
    teacher: Mapped["User"] = relationship(
        "User",
        back_populates="weekly_class_logs",
    )
    log_items: Mapped[list["WeeklyLogItem"]] = relationship(
        "WeeklyLogItem",
        back_populates="weekly_log",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    homework_packs: Mapped[list["HomeworkPack"]] = relationship(
        "HomeworkPack",
        back_populates="weekly_log",
        cascade="all, delete-orphan",
    )
    access_tokens: Mapped[list["WeeklyAccessToken"]] = relationship(
        "WeeklyAccessToken",
        back_populates="weekly_log",
        cascade="all, delete-orphan",
    )

    @property
    def curriculum_item_ids(self) -> list[uuid.UUID]:
        """Return deduplicated ordered list of curriculum item UUIDs in this log."""
        return list(dict.fromkeys(link.curriculum_item_id for link in self.log_items))

    @property
    def week_item_ids(self) -> list[uuid.UUID]:
        """Return week-level curriculum item UUIDs (day_index is None)."""
        return list(
            dict.fromkeys(
                link.curriculum_item_id
                for link in self.log_items
                if link.day_index is None
            )
        )

    @property
    def day_items(self) -> dict[int, list[uuid.UUID]]:
        """Return mapping of day_index (1..5) to ordered curriculum item UUIDs."""
        grouped: dict[int, list[uuid.UUID]] = {}
        for link in self.log_items:
            if link.day_index is not None and 1 <= link.day_index <= 5:
                bucket = grouped.setdefault(link.day_index, [])
                if link.curriculum_item_id not in bucket:
                    bucket.append(link.curriculum_item_id)
        return dict(sorted(grouped.items()))

    @property
    def day_notes(self) -> dict[int, str]:
        """Return mapping of day_index (1..5) to optional daily teacher focus note."""
        parsed: dict[int, str] = {}
        for raw_key, value in (self.day_notes_json or {}).items():
            try:
                day_idx = int(raw_key)
            except (TypeError, ValueError):
                continue
            if 1 <= day_idx <= 5 and isinstance(value, str) and value.strip():
                parsed[day_idx] = value
        return dict(sorted(parsed.items()))

    @property
    def published_days(self) -> list[int]:
        """Return sorted list of published day_index values (1..5).

        Backward compatibility: legacy published logs with an empty
        ``published_days_json`` are treated as full-week published ``[1, 2, 3, 4, 5]``.
        """
        if self.status != WeeklyLogStatus.PUBLISHED:
            return []
        raw_days = self.published_days_json or []
        valid_days = sorted(
            {
                int(day)
                for day in raw_days
                if isinstance(day, int) and 1 <= day <= 5
            }
        )
        return valid_days if valid_days else [1, 2, 3, 4, 5]

    @property
    def is_full_week_published(self) -> bool:
        """Return True when all 5 weekdays (Mon-Fri) are published."""
        return self.published_days == [1, 2, 3, 4, 5]


class WeeklyLogItem(BaseModel):
    """Normalized bridge table linking WeeklyClassLog to CurriculumItem (week or day)."""

    __tablename__ = "weekly_log_items"
    __table_args__ = (
        CheckConstraint(
            "day_index IS NULL OR (day_index >= 1 AND day_index <= 5)",
            name="ck_weekly_log_items_day_index_range",
        ),
        Index(
            "uq_weekly_log_items_log_item_week",
            "weekly_log_id",
            "curriculum_item_id",
            unique=True,
            sqlite_where=text("day_index IS NULL"),
            postgresql_where=text("day_index IS NULL"),
        ),
        Index(
            "uq_weekly_log_items_log_item_day",
            "weekly_log_id",
            "curriculum_item_id",
            "day_index",
            unique=True,
            sqlite_where=text("day_index IS NOT NULL"),
            postgresql_where=text("day_index IS NOT NULL"),
        ),
    )

    weekly_log_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    curriculum_item_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    day_index: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
    )

    weekly_log: Mapped["WeeklyClassLog"] = relationship(
        "WeeklyClassLog",
        back_populates="log_items",
    )
    curriculum_item: Mapped["CurriculumItem"] = relationship(
        "CurriculumItem",
        back_populates="weekly_log_links",
        lazy="selectin",
    )


class HomeworkPack(BaseModel):
    """Persisted homework pack (weekly daily, Friday quiz, reinforcement, festivity, or summer)."""

    __tablename__ = "homework_packs"
    __table_args__ = (
        Index(
            "uq_homework_packs_log_student_day",
            "weekly_log_id",
            "student_id",
            "day_index",
            unique=True,
            sqlite_where=text("weekly_log_id IS NOT NULL"),
            postgresql_where=text("weekly_log_id IS NOT NULL"),
        ),
        CheckConstraint(
            "pack_type IN ('daily', 'friday_quiz', 'phonics', "
            "'reinforcement', 'festivity', 'summer_review')",
            name="ck_homework_packs_pack_type_valid",
        ),
        CheckConstraint(
            "day_index >= 1 AND day_index <= 30",
            name="ck_homework_packs_day_index_range",
        ),
        CheckConstraint(
            "band_snapshot IN ('support', 'core', 'plus')",
            name="ck_homework_packs_band_snapshot_valid",
        ),
        CheckConstraint(
            "status IN ('pending', 'ready', 'in_progress', 'completed', 'failed')",
            name="ck_homework_packs_status_valid",
        ),
        CheckConstraint(
            "estimated_minutes > 0",
            name="ck_homework_packs_estimated_minutes_positive",
        ),
        Index("ix_homework_packs_student_target_date", "student_id", "target_date"),
        Index("ix_homework_packs_weekly_log_status", "weekly_log_id", "status"),
        Index("ix_homework_packs_student_source", "student_id", "assignment_source"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    weekly_log_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    assignment_source: Mapped[str] = mapped_column(
        String(30),
        default="weekly_log",
        server_default="weekly_log",
        nullable=False,
    )
    assigned_by_teacher_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    seasonal_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("seasonal_homework_plans.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    teacher_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pack_type: Mapped[HomeworkPackKind] = mapped_column(
        Enum(
            HomeworkPackKind,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    day_index: Mapped[int] = mapped_column(Integer, nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    band_snapshot: Mapped[LearningBand] = mapped_column(
        Enum(
            LearningBand,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
    )
    pack_title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    exercises_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_usage_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    quiz_result_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[HomeworkPackStatus] = mapped_column(
        Enum(
            HomeworkPackStatus,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=HomeworkPackStatus.PENDING,
        server_default=HomeworkPackStatus.PENDING.value,
        nullable=False,
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    weekly_log: Mapped["WeeklyClassLog | None"] = relationship(
        "WeeklyClassLog",
        back_populates="homework_packs",
    )
    course: Mapped["Course | None"] = relationship("Course")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    assigned_by_teacher: Mapped["User | None"] = relationship(
        "User", foreign_keys=[assigned_by_teacher_id]
    )
    attempts: Mapped[list["HomeworkAttempt"]] = relationship(
        "HomeworkAttempt",
        back_populates="pack",
        cascade="all, delete-orphan",
        order_by="HomeworkAttempt.created_at",
    )


class WeeklyAccessToken(BaseModel):
    """Zero-PII SHA-256 hashed weekly magic-link token for primary students."""

    __tablename__ = "weekly_access_tokens"
    __table_args__ = (
        UniqueConstraint(
            "weekly_log_id",
            "student_id",
            name="uq_weekly_access_tokens_log_student",
        ),
        Index(
            "ix_weekly_access_tokens_student_expires",
            "student_id",
            "expires_at",
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    weekly_log_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    weekly_log: Mapped["WeeklyClassLog"] = relationship(
        "WeeklyClassLog",
        back_populates="access_tokens",
    )
    student: Mapped["User"] = relationship("User")


class HomeworkAttempt(BaseModel):
    """Auditable record of a student's attempt on a single homework exercise."""

    __tablename__ = "homework_attempts"
    __table_args__ = (
        UniqueConstraint(
            "pack_id",
            "exercise_id",
            "attempt_number",
            name="uq_homework_attempts_pack_exercise_attempt",
        ),
        CheckConstraint(
            "attempt_number >= 1 AND attempt_number <= 3",
            name="ck_homework_attempts_attempt_number_valid",
        ),
        CheckConstraint(
            "response_time_ms >= 0",
            name="ck_homework_attempts_response_time_non_negative",
        ),
        Index("ix_homework_attempts_pack_exercise", "pack_id", "exercise_id"),
    )

    pack_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("homework_packs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exercise_id: Mapped[str] = mapped_column(String(64), nullable=False)
    curriculum_item_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    student_answer_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    pack: Mapped["HomeworkPack"] = relationship(
        "HomeworkPack",
        back_populates="attempts",
    )
    curriculum_item: Mapped["CurriculumItem | None"] = relationship("CurriculumItem")


class StudentGamificationStats(Base, TimestampMixin):
    """Effort-centered student streaks, stars, and consistency badges (1:1 User)."""

    __tablename__ = "student_gamification_stats"
    __table_args__ = (
        CheckConstraint(
            "current_streak >= 0",
            name="ck_student_gamification_current_streak_non_negative",
        ),
        CheckConstraint(
            "longest_streak >= 0",
            name="ck_student_gamification_longest_streak_non_negative",
        ),
        CheckConstraint(
            "total_stars >= 0",
            name="ck_student_gamification_total_stars_non_negative",
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    current_streak: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    longest_streak: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    total_stars: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    badges_json: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    last_practice_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    student: Mapped["User"] = relationship("User")


class StudentConceptMastery(BaseModel):
    """Per-student spaced-repetition (SRS) mastery state for a CurriculumItem."""

    __tablename__ = "student_concept_mastery"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "curriculum_item_id",
            name="uq_student_concept_mastery_student_item",
        ),
        CheckConstraint(
            "mastery_score >= 0.0 AND mastery_score <= 100.0",
            name="ck_student_concept_mastery_score_range",
        ),
        CheckConstraint(
            "consecutive_correct >= 0",
            name="ck_student_concept_mastery_consecutive_non_negative",
        ),
        CheckConstraint(
            "total_attempts >= 0 AND total_errors >= 0",
            name="ck_student_concept_mastery_counts_non_negative",
        ),
        CheckConstraint(
            "interval_days >= 1",
            name="ck_student_concept_mastery_interval_positive",
        ),
        Index(
            "ix_student_concept_mastery_student_due",
            "student_id",
            "next_review_at",
            "mastery_score",
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    curriculum_item_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    mastery_score: Mapped[float] = mapped_column(
        Float,
        default=50.0,
        server_default="50.0",
        nullable=False,
    )
    consecutive_correct: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    total_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    total_errors: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    interval_days: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )
    next_review_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    last_practiced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    student: Mapped["User"] = relationship("User")
    curriculum_item: Mapped["CurriculumItem"] = relationship(
        "CurriculumItem",
        lazy="selectin",
    )


class TeacherAlert(BaseModel):
    """Individual or group pedagogical alert generated for assigned teachers."""

    __tablename__ = "teacher_alerts"
    __table_args__ = (
        CheckConstraint(
            "alert_type IN ('inactive_student', 'high_error_student', "
            "'high_error_group')",
            name="ck_teacher_alerts_alert_type_valid",
        ),
        CheckConstraint(
            "severity IN ('warning', 'high')",
            name="ck_teacher_alerts_severity_valid",
        ),
        Index(
            "ix_teacher_alerts_course_log_resolved",
            "course_id",
            "weekly_log_id",
            "resolved_at",
        ),
        Index(
            "ix_teacher_alerts_log_type",
            "weekly_log_id",
            "alert_type",
        ),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    weekly_log_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    curriculum_item_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    alert_type: Mapped[TeacherAlertType] = mapped_column(
        Enum(
            TeacherAlertType,
            native_enum=False,
            length=30,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    severity: Mapped[TeacherAlertSeverity] = mapped_column(
        Enum(
            TeacherAlertSeverity,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    course: Mapped["Course"] = relationship("Course")
    weekly_log: Mapped["WeeklyClassLog"] = relationship("WeeklyClassLog")
    student: Mapped["User | None"] = relationship("User", foreign_keys=[student_id])
    curriculum_item: Mapped["CurriculumItem | None"] = relationship("CurriculumItem")
    resolver: Mapped["User | None"] = relationship("User", foreign_keys=[resolved_by])


class WeeklyFamilySummary(BaseModel):
    """Immutable AI family summary + optional teacher edit + public share tracking."""

    __tablename__ = "weekly_family_summaries"
    __table_args__ = (
        UniqueConstraint(
            "weekly_log_id",
            "student_id",
            name="uq_weekly_family_summaries_log_student",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'sent')",
            name="ck_weekly_family_summaries_status_valid",
        ),
        CheckConstraint(
            "open_count >= 0",
            name="ck_weekly_family_summaries_open_count_non_negative",
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    weekly_log_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_class_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    summary_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
    )
    share_token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[FamilySummaryStatus] = mapped_column(
        Enum(
            FamilySummaryStatus,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=FamilySummaryStatus.DRAFT,
        server_default=FamilySummaryStatus.DRAFT.value,
        nullable=False,
        index=True,
    )
    teacher_edited_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_usage_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    open_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    student: Mapped["User"] = relationship("User")
    weekly_log: Mapped["WeeklyClassLog"] = relationship("WeeklyClassLog")


class CurriculumIngestionJob(BaseModel):
    """Asynchronous AI curriculum ingestion job and editable draft (HW-BE-07)."""

    __tablename__ = "curriculum_ingestion_jobs"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('create', 'update')",
            name="ck_curriculum_ingestion_jobs_mode_valid",
        ),
        CheckConstraint(
            "status IN ('queued', 'processing', 'ready_for_review', "
            "'published', 'failed')",
            name="ck_curriculum_ingestion_jobs_status_valid",
        ),
        Index(
            "ix_curriculum_ingestion_jobs_profile_created",
            "target_profile_code",
            "created_at",
        ),
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_profile_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    mode: Mapped[CurriculumIngestionMode] = mapped_column(
        Enum(
            CurriculumIngestionMode,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=CurriculumIngestionMode.CREATE,
        server_default=CurriculumIngestionMode.CREATE.value,
        nullable=False,
    )
    status: Mapped[CurriculumIngestionStatus] = mapped_column(
        Enum(
            CurriculumIngestionStatus,
            native_enum=False,
            length=30,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        default=CurriculumIngestionStatus.QUEUED,
        server_default=CurriculumIngestionStatus.QUEUED.value,
        nullable=False,
        index=True,
    )
    source_files_meta: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    request_meta_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    draft_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    extraction_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    warnings_json: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    validation_errors: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    load_report_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_usage_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    creator: Mapped["User | None"] = relationship("User")


class SeasonalHomeworkPlan(BaseModel):
    """Published festivity (Halloween/Christmas/Easter/dynamic) or Summer Review homework plan."""

    __tablename__ = "seasonal_homework_plans"
    __table_args__ = (
        CheckConstraint(
            "length(trim(period_type)) >= 2 AND period_type = lower(period_type)",
            name="ck_seasonal_homework_plans_period_valid",
        ),
        CheckConstraint(
            "total_sessions >= 1 AND total_sessions <= 30",
            name="ck_seasonal_homework_plans_sessions_range",
        ),
        Index(
            "ix_seasonal_plans_profile_period_pub",
            "curriculum_profile_id",
            "period_type",
            "is_published",
        ),
    )

    course_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    curriculum_profile_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("curriculum_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    curriculum_item_ids_json: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=list,
        nullable=False,
    )
    total_sessions: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    open_for_pre_enrolled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    available_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    course: Mapped["Course | None"] = relationship("Course")
    curriculum_profile: Mapped["CurriculumProfile"] = relationship("CurriculumProfile")
    creator: Mapped["User | None"] = relationship("User")
