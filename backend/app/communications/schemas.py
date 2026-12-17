"""Pydantic v2 schemas for bidirectional teacher <-> parent communications."""

import uuid
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.communications.models import CommunicationScope
from app.models.academic import UserRole


class ThreadCreateRequest(BaseModel):
    """Create a group broadcast or individual bidirectional thread."""

    model_config = ConfigDict(extra="forbid")

    course_id: uuid.UUID
    scope: CommunicationScope
    student_id: uuid.UUID | None = None
    subject: str = Field(..., min_length=2, max_length=200)
    body: str = Field(..., min_length=1, max_length=4000)
    send_email_copy: bool = False

    @field_validator("subject", "body")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El campo no puede estar vacío.")
        return cleaned

    @model_validator(mode="after")
    def _validate_scope_student(self) -> Self:
        if self.scope == CommunicationScope.INDIVIDUAL and self.student_id is None:
            raise ValueError(
                "Debes indicar un estudiante para una comunicación individual."
            )
        if self.scope == CommunicationScope.COURSE_GROUP and self.student_id is not None:
            raise ValueError(
                "Un comunicado grupal no puede estar limitado a un solo estudiante."
            )
        return self


class MessageCreateRequest(BaseModel):
    """Reply to an existing communication thread."""

    model_config = ConfigDict(extra="forbid")

    body: str = Field(..., min_length=1, max_length=4000)
    visible_to_parent_id: uuid.UUID | None = Field(
        default=None,
        description=(
            "Optional parent UUID when a teacher replies privately to a specific "
            "family inside a course_group announcement."
        ),
    )
    send_email_copy: bool = False

    @field_validator("body")
    @classmethod
    def _strip_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El mensaje no puede estar vacío.")
        return cleaned


class CommunicationMessageSchema(BaseModel):
    """Serialized message inside a bidirectional communication thread."""

    id: uuid.UUID
    thread_id: uuid.UUID
    sender_id: uuid.UUID | None = None
    sender_name: str
    sender_role: UserRole | None = None
    body: str
    is_private_reply: bool = False
    visible_to_parent_id: uuid.UUID | None = None
    visible_to_parent_name: str | None = None
    created_at: datetime


class CommunicationThreadSummarySchema(BaseModel):
    """Inbox row for a group or individual teacher <-> parent thread."""

    id: uuid.UUID
    course_id: uuid.UUID
    course_code: str
    course_name: str
    scope: CommunicationScope
    student_id: uuid.UUID | None = None
    student_name: str | None = None
    subject: str
    created_by_name: str
    last_message_at: datetime
    last_message_preview: str
    message_count: int = 0
    unread: bool = False
    read_by_count: int = 0
    total_target_parents: int = 0
    created_at: datetime


class CommunicationEmailDeliverySchema(BaseModel):
    """Non-PII delivery outcome summary when send_email_copy=True."""

    requested: bool = False
    sent_count: int = 0
    failed_count: int = 0
    skipped_no_email: int = 0
    delivery_channel: Literal[
        "smtp",
        "partial",
        "smtp_unconfigured",
        "no_recipient_email",
        "smtp_error",
        "not_requested",
    ] = "not_requested"
    detail: str = ""


class CommunicationThreadDetailSchema(CommunicationThreadSummarySchema):
    """Full thread detail including messages visible to the authenticated user."""

    messages: list[CommunicationMessageSchema] = Field(default_factory=list)
    email_delivery: CommunicationEmailDeliverySchema | None = None


class UnreadCountResponse(BaseModel):
    """Lightweight unread thread counter for navigation badges."""

    unread_threads: int = Field(default=0, ge=0)
