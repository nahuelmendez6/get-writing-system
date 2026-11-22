import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TokenUsageCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: str | None = Field(
        default=None, description="Optional submission identifier"
    )
    operation_type: str = Field(
        default="writing_evaluation",
        description="Type of AI operation (writing, ocr, ai_detector, benchmark)",
    )
    provider: str = Field(
        default="openai",
        description="LLM provider (openai, anthropic, gemini, mock)",
    )
    model_name: str = Field(
        default="gpt-4o", description="Model identifier used for inference"
    )
    prompt_tokens: int = Field(
        ..., ge=0, description="Measured prompt/input tokens"
    )
    completion_tokens: int = Field(
        ..., ge=0, description="Measured completion/output tokens"
    )
    total_tokens: int | None = Field(
        default=None,
        ge=0,
        description="Total tokens (auto-computed as prompt + completion if None)",
    )
    estimated_cost_usd: float | None = Field(
        default=None,
        ge=0.0,
        description="Estimated cost in USD (auto-computed if None)",
    )
    metadata_json: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional metadata or node-level breakdown",
    )


class TokenUsageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    submission_id: str | None
    operation_type: str
    provider: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    metadata_json: dict[str, Any]
    created_at: datetime


class ModelConsumptionBreakdown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    operations_count: int


class OperationConsumptionBreakdown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_tokens: int
    estimated_cost_usd: float
    count: int


class ConsumptionSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_prompt_tokens: int = Field(..., ge=0)
    total_completion_tokens: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    total_estimated_cost_usd: float = Field(..., ge=0.0)
    total_operations_count: int = Field(..., ge=0)
    by_model: dict[str, ModelConsumptionBreakdown] = Field(default_factory=dict)
    by_operation: dict[str, OperationConsumptionBreakdown] = Field(
        default_factory=dict
    )


class TokenBudgetConfigCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(
        default="default", max_length=100, description="Human identifier"
    )
    period: Literal["daily", "monthly", "all_time"] = Field(
        default="monthly", description="Budget evaluation cycle"
    )
    max_budget_usd: float = Field(
        ..., gt=0.0, description="Spending ceiling in USD"
    )
    warning_threshold_pct: float = Field(
        default=80.0,
        ge=1.0,
        le=100.0,
        description="Soft alert threshold percentage",
    )
    critical_threshold_pct: float = Field(
        default=100.0,
        ge=1.0,
        le=200.0,
        description="Hard limit threshold percentage",
    )
    is_active: bool = Field(
        default=True, description="Whether this budget is enforced"
    )


class TokenBudgetConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    period: str
    max_budget_usd: float
    warning_threshold_pct: float
    critical_threshold_pct: float
    is_active: bool
    created_at: datetime


class TokenAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    budget_config_id: uuid.UUID
    alert_level: str
    current_spend_usd: float
    budget_limit_usd: float
    percentage_used: float
    message: str
    is_acknowledged: bool
    created_at: datetime


class BudgetStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    budget_config: TokenBudgetConfigResponse | None
    current_spend_usd: float
    budget_limit_usd: float
    percentage_used: float
    status: Literal["NORMAL", "WARNING", "EXCEEDED", "NO_BUDGET_CONFIGURED"]
    active_alerts_count: int


class BudgetCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    can_proceed: bool = Field(
        ...,
        description="True if within budget; False if hard cap exceeded",
    )
    status: Literal["NORMAL", "WARNING", "EXCEEDED"]
    current_spend_usd: float
    budget_limit_usd: float
    percentage_used: float
    warning_message: str | None = None
