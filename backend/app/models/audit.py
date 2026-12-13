"""System audit and operational event log entity for superadmin observability."""

import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.core.models import BaseModel


class AuditLogLevel(StrEnum):
    """Severity levels for persisted system audit events."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class SystemAuditLog(BaseModel):
    """Sanitized operational & security event log (zero PII, zero secrets)."""

    __tablename__ = "system_audit_logs"
    __table_args__ = (
        CheckConstraint(
            "level IN ('INFO', 'WARNING', 'ERROR')",
            name="ck_system_audit_logs_level_valid",
        ),
        Index("ix_system_audit_logs_created_at", "created_at"),
        Index("ix_system_audit_logs_level_category", "level", "category"),
    )

    level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    target_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
