"""SQLAlchemy ORM models for bidirectional teacher <-> parent communications."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import BaseModel

if TYPE_CHECKING:
    from app.models.academic import Course, User


class CommunicationScope(StrEnum):
    """Audience scope for a teacher <-> parent communication thread."""

    COURSE_GROUP = "course_group"
    INDIVIDUAL = "individual"


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


class CommunicationThread(BaseModel):
    """Bidirectional thread: either a course-wide announcement or a 1-to-1 family thread."""

    __tablename__ = "communication_threads"
    __table_args__ = (
        CheckConstraint(
            "scope IN ('course_group', 'individual')",
            name="ck_communication_threads_scope_valid",
        ),
        Index(
            "ix_communication_threads_course_last_msg",
            "course_id",
            "last_message_at",
        ),
        Index("ix_communication_threads_student_id", "student_id"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scope: Mapped[CommunicationScope] = mapped_column(
        Enum(
            CommunicationScope,
            native_enum=False,
            length=20,
            values_callable=_enum_values,
            validate_strings=True,
        ),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    course: Mapped["Course"] = relationship("Course")
    student: Mapped["User | None"] = relationship("User", foreign_keys=[student_id])
    creator: Mapped["User | None"] = relationship("User", foreign_keys=[created_by_id])
    messages: Mapped[list["CommunicationMessage"]] = relationship(
        "CommunicationMessage",
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="CommunicationMessage.created_at",
    )
    read_receipts: Mapped[list["CommunicationReadReceipt"]] = relationship(
        "CommunicationReadReceipt",
        back_populates="thread",
        cascade="all, delete-orphan",
    )


class CommunicationMessage(BaseModel):
    """Single message within a CommunicationThread.

    When a parent replies inside a `course_group` thread, `visible_to_parent_id`
    is set to that parent's UUID so the reply is private to the teacher and that
    family (zero cross-family leakage).
    """

    __tablename__ = "communication_messages"
    __table_args__ = (
        Index("ix_communication_messages_thread_created", "thread_id", "created_at"),
    )

    thread_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("communication_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    visible_to_parent_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    send_email_copy: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    thread: Mapped["CommunicationThread"] = relationship(
        "CommunicationThread",
        back_populates="messages",
    )
    sender: Mapped["User | None"] = relationship("User", foreign_keys=[sender_id])
    visible_to_parent: Mapped["User | None"] = relationship(
        "User", foreign_keys=[visible_to_parent_id]
    )


class CommunicationReadReceipt(BaseModel):
    """Tracks each user's last read timestamp on a CommunicationThread."""

    __tablename__ = "communication_read_receipts"
    __table_args__ = (
        UniqueConstraint(
            "thread_id",
            "user_id",
            name="uq_communication_read_receipts_thread_user",
        ),
    )

    thread_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("communication_threads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    last_read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    thread: Mapped["CommunicationThread"] = relationship(
        "CommunicationThread",
        back_populates="read_receipts",
    )
    user: Mapped["User"] = relationship("User")
