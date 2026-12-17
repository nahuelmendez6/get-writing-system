"""SQLAlchemy model for staff bug reports and feature suggestions (SuperAdmin-only inbox)."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import BaseModel


class FeedbackReportType(StrEnum):
    """Allowed report categories submitted by teachers and admins."""

    BUG = "bug"
    SUGGESTION = "suggestion"


class FeedbackPriority(StrEnum):
    """Self-reported or triaged priority level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class FeedbackStatus(StrEnum):
    """SuperAdmin triage lifecycle statuses."""

    OPEN = "open"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class FeedbackReport(BaseModel):
    """Bug report or suggestion submitted by TEACHER/ADMIN, readable ONLY by SUPERADMIN."""

    __tablename__ = "feedback_reports"
    __table_args__ = (
        CheckConstraint(
            "report_type IN ('bug', 'suggestion')",
            name="ck_feedback_reports_type_valid",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_feedback_reports_priority_valid",
        ),
        CheckConstraint(
            "status IN ('open', 'in_review', 'resolved', 'dismissed')",
            name="ck_feedback_reports_status_valid",
        ),
        Index("ix_feedback_reports_status_type", "status", "report_type"),
    )

    reporter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reporter_name: Mapped[str] = mapped_column(String(200), nullable=False)
    reporter_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reporter_role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, default=FeedbackPriority.MEDIUM.value
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    page_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=FeedbackStatus.OPEN.value, index=True
    )
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
