from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HealthCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str = Field(
        ..., description="Overall service status ('healthy', 'degraded')"
    )
    environment: str = Field(
        ...,
        description="Environment ('development', 'staging', 'production')",
    )
    version: str = Field(..., description="Backend version")
    database: str = Field(..., description="Database status ('connected', 'disconnected')")
    timestamp: datetime = Field(
        ..., description="UTC timestamp of the health check"
    )


class ErrorDetail(BaseModel):
    error_code: str = Field(..., description="Canonical error code")
    message: str = Field(..., description="Explanatory message for the client")
    details: dict[str, Any] = Field(
        default_factory=dict, description="Additional failure metadata"
    )


class StandardErrorResponse(BaseModel):
    detail: ErrorDetail
