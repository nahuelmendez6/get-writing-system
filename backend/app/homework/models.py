import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.models import BaseModel

if TYPE_CHECKING:
    from app.models.academic import Course, User


class UnitType(StrEnum):
    """Classification of curricular units across Get Idiomas levels."""

    BOOK = "book"
    BRIDGING = "bridging"
    PHONICS = "phonics"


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
    )

    code: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    age_min: Mapped[int] = mapped_column(Integer, nullable=False)
    age_max: Mapped[int] = mapped_column(Integer, nullable=False)
    cefr_level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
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
    """Curricular unit (booklet, bridging module, or phonics block) inside a profile."""

    __tablename__ = "curriculum_units"
    __table_args__ = (
        CheckConstraint(
            "unit_type IN ('book', 'bridging', 'phonics')",
            name="ck_curriculum_units_unit_type_valid",
        ),
        CheckConstraint(
            "term >= 1 AND term <= 3",
            name="ck_curriculum_units_term_range",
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

    @property
    def curriculum_item_ids(self) -> list[uuid.UUID]:
        """Return ordered list of curriculum item UUIDs associated with this log."""
        return [link.curriculum_item_id for link in self.log_items]


class WeeklyLogItem(BaseModel):
    """Normalized bridge table linking WeeklyClassLog to CurriculumItem."""

    __tablename__ = "weekly_log_items"
    __table_args__ = (
        UniqueConstraint(
            "weekly_log_id",
            "curriculum_item_id",
            name="uq_weekly_log_items_log_item",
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

    weekly_log: Mapped["WeeklyClassLog"] = relationship(
        "WeeklyClassLog",
        back_populates="log_items",
    )
    curriculum_item: Mapped["CurriculumItem"] = relationship(
        "CurriculumItem",
        back_populates="weekly_log_links",
        lazy="selectin",
    )
