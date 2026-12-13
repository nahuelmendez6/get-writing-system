"""Pydantic schemas for the SuperAdmin Backoffice (/api/v1/admin/*) endpoints."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.consumption import BudgetStatusResponse, ConsumptionSummaryResponse


class ServiceHealthItem(BaseModel):
    """Operational probe result for an individual infrastructure dependency."""

    name: str
    status: Literal["healthy", "degraded", "unavailable", "unconfigured"]
    latency_ms: float | None = None
    detail: str


class SystemHealthDetailResponse(BaseModel):
    """Aggregated deep health report across all platform services."""

    overall_status: Literal["healthy", "degraded"]
    environment: str
    version: str
    checked_at: datetime
    services: list[ServiceHealthItem]


class UserRoleCountsSchema(BaseModel):
    """Breakdown of user accounts by role and activation state."""

    superadmin: int = 0
    admin: int = 0
    teacher: int = 0
    student: int = 0
    parent: int = 0
    total: int = 0
    active: int = 0
    inactive: int = 0


class HomeworkOpsMetricsSchema(BaseModel):
    """Operational counters across Homework Agent, curricula, and communications."""

    total_packs: int = 0
    ready_packs: int = 0
    completed_packs: int = 0
    failed_packs: int = 0
    total_attempts: int = 0
    weekly_logs_published: int = 0
    open_teacher_alerts: int = 0
    family_summaries_draft: int = 0
    family_summaries_sent: int = 0
    curriculum_profiles: int = 0
    ingestion_jobs_failed: int = 0
    communication_threads: int = 0


class ObservabilityLinksSchema(BaseModel):
    """Optional web URLs for external Docker observability tools."""

    dozzle_url: str | None = None
    flower_url: str | None = None


class AdminOverviewResponse(BaseModel):
    """Master dashboard payload for the SuperAdmin Backoffice."""

    generated_at: datetime
    environment: str
    version: str
    users: UserRoleCountsSchema
    active_courses: int
    inactive_courses: int
    homework: HomeworkOpsMetricsSchema
    consumption_summary: ConsumptionSummaryResponse
    budget_status: BudgetStatusResponse
    recent_error_count_24h: int
    observability_links: ObservabilityLinksSchema


class AuditLogEntrySchema(BaseModel):
    """Serialized operational/security audit event."""

    id: uuid.UUID
    level: Literal["INFO", "WARNING", "ERROR"]
    category: str
    action: str
    message: str
    actor_user_id: uuid.UUID | None = None
    actor_name: str | None = None
    actor_role: str | None = None
    target_type: str | None = None
    target_id: str | None = None
    ip_address: str | None = None
    details_json: dict[str, Any] | None = None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """Paginated audit log listing response."""

    items: list[AuditLogEntrySchema]
    total: int
    limit: int
    offset: int


AllowedManualTaskKey = Literal[
    "nightly_packs",
    "alerts_midweek",
    "alerts_end_of_week",
    "sunday_family_summaries",
]


class ScheduledTaskInfoSchema(BaseModel):
    """Descriptor for an operational Celery task exposed in the Backoffice."""

    task_key: AllowedManualTaskKey
    task_name: str
    label: str
    description: str
    schedule: str
    can_trigger_manually: bool = True


class TriggerTaskRequest(BaseModel):
    """Request to manually trigger an allowlisted operational Celery task."""

    task_key: AllowedManualTaskKey = Field(
        ..., description="Whitelisted operational task identifier"
    )


class TriggerTaskResponse(BaseModel):
    """Result of a manual operational task trigger."""

    task_key: AllowedManualTaskKey
    celery_task_id: str | None = None
    status: Literal["queued", "executed_sync", "failed"]
    message: str
    result_preview: dict[str, Any] | None = None
