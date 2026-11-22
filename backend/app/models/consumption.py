import uuid
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.models import BaseModel


class TokenUsageRecord(BaseModel):
    """Persistent log of token consumption and monetary cost per AI operation."""

    __tablename__ = "token_usage_records"

    submission_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )
    operation_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="writing_evaluation", index=True
    )
    provider: Mapped[str] = mapped_column(
        String(50), nullable=False, default="openai"
    )
    model_name: Mapped[str] = mapped_column(
        String(100), nullable=False, default="gpt-4o"
    )
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )


class TokenBudgetConfig(BaseModel):
    """Spending limit configuration and notification thresholds."""

    __tablename__ = "token_budget_configs"

    name: Mapped[str] = mapped_column(String(100), nullable=False, default="default")
    period: Mapped[str] = mapped_column(
        String(20), nullable=False, default="monthly"
    )  # daily, monthly, all_time
    max_budget_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=50.0
    )
    warning_threshold_pct: Mapped[float] = mapped_column(
        Float, nullable=False, default=80.0
    )
    critical_threshold_pct: Mapped[float] = mapped_column(
        Float, nullable=False, default=100.0
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    alerts: Mapped[list["TokenAlertLog"]] = relationship(
        "TokenAlertLog",
        back_populates="budget_config",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="desc(TokenAlertLog.created_at)",
    )


class TokenAlertLog(BaseModel):
    """Audit log of reactive spending alerts triggered when thresholds are breached."""

    __tablename__ = "token_alert_logs"

    budget_config_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("token_budget_configs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_level: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # WARNING, CRITICAL
    current_spend_usd: Mapped[float] = mapped_column(Float, nullable=False)
    budget_limit_usd: Mapped[float] = mapped_column(Float, nullable=False)
    percentage_used: Mapped[float] = mapped_column(Float, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_acknowledged: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    budget_config: Mapped["TokenBudgetConfig"] = relationship(
        "TokenBudgetConfig",
        back_populates="alerts",
    )
