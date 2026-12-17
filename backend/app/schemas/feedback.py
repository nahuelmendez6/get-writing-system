"""Pydantic v2 schemas for staff bug reports and feature suggestions."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

FeedbackTypeLiteral = Literal["bug", "suggestion"]
FeedbackPriorityLiteral = Literal["low", "medium", "high"]
FeedbackStatusLiteral = Literal["open", "in_review", "resolved", "dismissed"]


class FeedbackCreateRequest(BaseModel):
    """Payload submitted by teachers, admins, or superadmin."""

    model_config = ConfigDict(extra="forbid")

    report_type: FeedbackTypeLiteral
    priority: FeedbackPriorityLiteral = "medium"
    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(..., min_length=10, max_length=4000)
    page_url: str | None = Field(default=None, max_length=255)

    @field_validator("title", "description")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @field_validator("page_url")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class FeedbackSubmitResponse(BaseModel):
    """Lightweight confirmation returned to the reporting teacher/admin."""

    id: uuid.UUID
    report_type: FeedbackTypeLiteral
    priority: FeedbackPriorityLiteral
    title: str
    status: FeedbackStatusLiteral
    created_at: datetime
    message: str


class FeedbackReportItemSchema(BaseModel):
    """Full feedback item strictly visible ONLY to SUPERADMIN."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reporter_user_id: uuid.UUID | None = None
    reporter_name: str
    reporter_email: str | None = None
    reporter_role: str
    report_type: FeedbackTypeLiteral
    priority: FeedbackPriorityLiteral
    title: str
    description: str
    page_url: str | None = None
    status: FeedbackStatusLiteral
    admin_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class FeedbackListResponse(BaseModel):
    """Paginated SuperAdmin feedback inbox response with KPI counts."""

    items: list[FeedbackReportItemSchema]
    total: int
    open_count: int
    bug_count: int
    suggestion_count: int
    limit: int
    offset: int


class FeedbackUpdateRequest(BaseModel):
    """Partial triage update executed strictly by SUPERADMIN."""

    model_config = ConfigDict(extra="forbid")

    status: FeedbackStatusLiteral | None = None
    priority: FeedbackPriorityLiteral | None = None
    admin_notes: str | None = Field(default=None, max_length=4000)

    @field_validator("admin_notes")
    @classmethod
    def _strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
