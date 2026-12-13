import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.consumption import ConsumptionManager
from app.core.database import get_db_session
from app.core.security import require_superadmin
from app.models.academic import User
from app.models.consumption import TokenUsageRecord
from app.schemas.consumption import (
    BudgetCheckResponse,
    BudgetStatusResponse,
    ConsumptionSummaryResponse,
    TokenAlertResponse,
    TokenBudgetConfigCreate,
    TokenBudgetConfigResponse,
    TokenUsageCreate,
    TokenUsageResponse,
)

router = APIRouter()


@router.post(
    "/records",
    response_model=TokenUsageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record token consumption entry",
)
async def record_token_usage(
    usage_in: TokenUsageCreate,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> TokenUsageResponse:
    """Record token consumption for an evaluation and check thresholds."""
    record = await ConsumptionManager.record_usage(db, usage_in)
    return TokenUsageResponse(
        id=record.id,
        submission_id=record.submission_id,
        operation_type=record.operation_type,
        provider=record.provider,
        model_name=record.model_name,
        prompt_tokens=record.prompt_tokens,
        completion_tokens=record.completion_tokens,
        total_tokens=record.total_tokens,
        estimated_cost_usd=record.estimated_cost_usd,
        metadata_json=record.metadata_json,
        created_at=record.created_at,
    )


@router.get(
    "/records",
    response_model=list[TokenUsageResponse],
    status_code=status.HTTP_200_OK,
    summary="List recent token consumption records",
)
async def list_token_usage_records(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TokenUsageResponse]:
    """Retrieve paginated token usage logs ordered from newest to oldest."""
    stmt = (
        select(TokenUsageRecord)
        .order_by(desc(TokenUsageRecord.created_at))
        .limit(limit)
        .offset(offset)
    )
    records = (await db.execute(stmt)).scalars().all()
    return [
        TokenUsageResponse(
            id=r.id,
            submission_id=r.submission_id,
            operation_type=r.operation_type,
            provider=r.provider,
            model_name=r.model_name,
            prompt_tokens=r.prompt_tokens,
            completion_tokens=r.completion_tokens,
            total_tokens=r.total_tokens,
            estimated_cost_usd=r.estimated_cost_usd,
            metadata_json=r.metadata_json,
            created_at=r.created_at,
        )
        for r in records
    ]


@router.get(
    "/summary",
    response_model=ConsumptionSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get aggregated consumption and cost analytics",
)
async def get_consumption_summary(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> ConsumptionSummaryResponse:
    """Returns total tokens, financial spend, and breakdowns by model and operation."""
    return await ConsumptionManager.get_summary(db)


@router.get(
    "/budget",
    response_model=BudgetStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get active budget and spend threshold status",
)
async def get_budget_status(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> BudgetStatusResponse:
    """Return active budget ceiling, current spend, % used, and alerts count."""
    return await ConsumptionManager.get_budget_status(db)


@router.post(
    "/budget",
    response_model=TokenBudgetConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Configure spending budget ceiling and alert thresholds",
)
async def configure_budget(
    budget_in: TokenBudgetConfigCreate,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    superadmin: Annotated[User, Depends(require_superadmin)],
) -> TokenBudgetConfigResponse:
    """Set a budget limit with soft warning and hard critical triggers."""
    budget = await ConsumptionManager.configure_budget(db, budget_in)
    await record_audit_event(
        db,
        category="consumption",
        action="consumption.budget_updated",
        message=(
            f"Presupuesto IA '{budget.name}' ({budget.period}) actualizado a "
            f"${budget.max_budget_usd:.2f} USD."
        ),
        actor_user_id=superadmin.id,
        actor_role=superadmin.role.value,
        target_type="token_budget_config",
        target_id=str(budget.id),
        details={
            "period": budget.period,
            "max_budget_usd": budget.max_budget_usd,
            "warning_threshold_pct": budget.warning_threshold_pct,
            "critical_threshold_pct": budget.critical_threshold_pct,
        },
        commit=True,
    )
    return TokenBudgetConfigResponse(
        id=budget.id,
        name=budget.name,
        period=budget.period,
        max_budget_usd=budget.max_budget_usd,
        warning_threshold_pct=budget.warning_threshold_pct,
        critical_threshold_pct=budget.critical_threshold_pct,
        is_active=budget.is_active,
        created_at=budget.created_at,
    )


@router.get(
    "/alerts",
    response_model=list[TokenAlertResponse],
    status_code=status.HTTP_200_OK,
    summary="List reactive token spending alert logs",
)
async def list_alerts(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
    acknowledged: Annotated[bool | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[TokenAlertResponse]:
    """Retrieve list of generated budget alerts with optional filter."""
    alerts = await ConsumptionManager.list_alerts(
        db, acknowledged=acknowledged, limit=limit
    )
    return [
        TokenAlertResponse(
            id=a.id,
            budget_config_id=a.budget_config_id,
            alert_level=a.alert_level,
            current_spend_usd=a.current_spend_usd,
            budget_limit_usd=a.budget_limit_usd,
            percentage_used=a.percentage_used,
            message=a.message,
            is_acknowledged=a.is_acknowledged,
            created_at=a.created_at,
        )
        for a in alerts
    ]


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=TokenAlertResponse,
    status_code=status.HTTP_200_OK,
    summary="Acknowledge a budget warning or critical alert",
)
async def acknowledge_alert(
    alert_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    superadmin: Annotated[User, Depends(require_superadmin)],
) -> TokenAlertResponse:
    """Marks an alert as reviewed/acknowledged by administrative staff."""
    alert = await ConsumptionManager.acknowledge_alert(db, alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID {alert_id} not found",
        )
    await record_audit_event(
        db,
        category="consumption",
        action="consumption.alert_acknowledged",
        message=f"Alerta de presupuesto ({alert.alert_level}) revisada.",
        actor_user_id=superadmin.id,
        actor_role=superadmin.role.value,
        target_type="token_alert_log",
        target_id=str(alert.id),
        commit=True,
    )
    return TokenAlertResponse(
        id=alert.id,
        budget_config_id=alert.budget_config_id,
        alert_level=alert.alert_level,
        current_spend_usd=alert.current_spend_usd,
        budget_limit_usd=alert.budget_limit_usd,
        percentage_used=alert.percentage_used,
        message=alert.message,
        is_acknowledged=alert.is_acknowledged,
        created_at=alert.created_at,
    )


@router.get(
    "/check",
    response_model=BudgetCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Pre-flight check of budget availability",
)
async def check_budget_availability(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> BudgetCheckResponse:
    """Pre-flight check endpoint for workers before triggering LLM calls."""
    return await ConsumptionManager.check_budget_availability(db)
