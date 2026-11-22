from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.consumption import (
    TokenAlertLog,
    TokenBudgetConfig,
    TokenUsageRecord,
)
from app.schemas.consumption import (
    BudgetCheckResponse,
    BudgetStatusResponse,
    ConsumptionSummaryResponse,
    ModelConsumptionBreakdown,
    OperationConsumptionBreakdown,
    TokenBudgetConfigCreate,
    TokenBudgetConfigResponse,
    TokenUsageCreate,
)

# Rate cards per 1M tokens (USD)
FALLBACK_RATE_CARDS: Final[dict[str, tuple[float, float]]] = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "claude-3-5-sonnet": (3.00, 15.00),
    "claude-3-haiku": (0.25, 1.25),
    "gemini-1.5-pro": (1.25, 5.00),
    "gemini-1.5-flash": (0.075, 0.30),
    "mock": (0.0, 0.0),
}


def compute_fallback_cost(
    prompt_tokens: int,
    completion_tokens: int,
    model_name: str,
) -> float:
    normalized = model_name.strip().lower()
    rates = FALLBACK_RATE_CARDS.get("gpt-4o")
    for key, val in FALLBACK_RATE_CARDS.items():
        if key in normalized:
            rates = val
            break

    in_rate, out_rate = rates if rates else (2.50, 10.00)
    cost = (prompt_tokens / 1_000_000.0) * in_rate + (
        completion_tokens / 1_000_000.0
    ) * out_rate
    return round(cost, 6)


class ConsumptionManager:
    """Manages token consumption records, budget enforcement, and reactive alerting."""

    @classmethod
    async def record_usage(
        cls,
        session: AsyncSession,
        usage_in: TokenUsageCreate,
    ) -> TokenUsageRecord:
        """Insert a token usage entry and evaluate budget thresholds for alerting."""
        total_toks = (
            usage_in.total_tokens
            if usage_in.total_tokens is not None
            else (usage_in.prompt_tokens + usage_in.completion_tokens)
        )
        cost = (
            usage_in.estimated_cost_usd
            if usage_in.estimated_cost_usd is not None
            else compute_fallback_cost(
                usage_in.prompt_tokens,
                usage_in.completion_tokens,
                usage_in.model_name,
            )
        )

        record = TokenUsageRecord(
            submission_id=usage_in.submission_id,
            operation_type=usage_in.operation_type,
            provider=usage_in.provider,
            model_name=usage_in.model_name,
            prompt_tokens=usage_in.prompt_tokens,
            completion_tokens=usage_in.completion_tokens,
            total_tokens=total_toks,
            estimated_cost_usd=cost,
            metadata_json=usage_in.metadata_json,
        )
        session.add(record)
        await session.flush()

        logger.info(
            "Token usage: %d in, %d out, $%.6f cost for '%s'",
            record.prompt_tokens,
            record.completion_tokens,
            record.estimated_cost_usd,
            record.operation_type,
        )

        # Trigger budget evaluation and alert check
        await cls._evaluate_budget_and_alert(session)
        await session.commit()
        await session.refresh(record)
        return record

    @classmethod
    async def _evaluate_budget_and_alert(
        cls,
        session: AsyncSession,
    ) -> None:
        """Evaluate spending against active budget and generate alerts."""
        stmt = (
            select(TokenBudgetConfig)
            .where(TokenBudgetConfig.is_active.is_(True))
            .order_by(desc(TokenBudgetConfig.created_at))
            .limit(1)
        )
        result = await session.execute(stmt)
        budget = result.scalars().first()

        if not budget:
            return

        current_spend = await cls._calculate_spend_for_period(
            session, budget.period
        )
        pct_used = (
            (current_spend / budget.max_budget_usd) * 100.0
            if budget.max_budget_usd > 0
            else 0.0
        )

        # Check critical limit
        if pct_used >= budget.critical_threshold_pct:
            await cls._ensure_alert(
                session=session,
                budget=budget,
                alert_level="CRITICAL",
                current_spend=current_spend,
                pct_used=pct_used,
            )
        # Check soft warning limit
        elif pct_used >= budget.warning_threshold_pct:
            await cls._ensure_alert(
                session=session,
                budget=budget,
                alert_level="WARNING",
                current_spend=current_spend,
                pct_used=pct_used,
            )

    @classmethod
    async def _ensure_alert(
        cls,
        session: AsyncSession,
        budget: TokenBudgetConfig,
        alert_level: str,
        current_spend: float,
        pct_used: float,
    ) -> None:
        """Create alert if unacknowledged alert of level doesn't exist."""
        recent_cutoff = datetime.now(UTC) - timedelta(hours=24)
        stmt = (
            select(TokenAlertLog)
            .where(
                TokenAlertLog.budget_config_id == budget.id,
                TokenAlertLog.alert_level == alert_level,
                TokenAlertLog.created_at >= recent_cutoff,
                TokenAlertLog.is_acknowledged.is_(False),
            )
            .limit(1)
        )
        existing = (await session.execute(stmt)).scalars().first()
        if existing:
            return

        msg = (
            f"Alerta [{alert_level}]: Gasto ${current_spend:.2f} "
            f"supera el {pct_used:.1f}% del presupuesto (${budget.max_budget_usd:.2f}) "
            f"en periodo '{budget.period}'."
        )

        alert = TokenAlertLog(
            budget_config_id=budget.id,
            alert_level=alert_level,
            current_spend_usd=current_spend,
            budget_limit_usd=budget.max_budget_usd,
            percentage_used=pct_used,
            message=msg,
            is_acknowledged=False,
        )
        session.add(alert)
        logger.warning(
            "DISPARADA ALERTA DE PRESUPUESTO [%s]: %s", alert_level, msg
        )

    @classmethod
    async def _calculate_spend_for_period(
        cls,
        session: AsyncSession,
        period: str,
    ) -> float:
        """Calculate total spend in USD for the specified budget period."""
        now = datetime.now(UTC)
        start_date: datetime | None = None

        if period == "daily":
            start_date = datetime(
                now.year, now.month, now.day, tzinfo=UTC
            )
        elif period == "monthly":
            start_date = datetime(now.year, now.month, 1, tzinfo=UTC)

        stmt = select(func.coalesce(func.sum(TokenUsageRecord.estimated_cost_usd), 0.0))
        if start_date:
            stmt = stmt.where(TokenUsageRecord.created_at >= start_date)

        total: float = (await session.execute(stmt)).scalar() or 0.0
        return round(float(total), 4)

    @classmethod
    async def get_summary(
        cls,
        session: AsyncSession,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ConsumptionSummaryResponse:
        """Generate aggregated consumption summary and multi-dimensional breakdown."""
        query = select(TokenUsageRecord)
        if start_date:
            query = query.where(TokenUsageRecord.created_at >= start_date)
        if end_date:
            query = query.where(TokenUsageRecord.created_at <= end_date)

        records = (await session.execute(query)).scalars().all()

        total_prompt = 0
        total_completion = 0
        total_toks = 0
        total_cost = 0.0

        by_model_raw: dict[str, dict[str, Any]] = {}
        by_op_raw: dict[str, dict[str, Any]] = {}

        for r in records:
            total_prompt += r.prompt_tokens
            total_completion += r.completion_tokens
            total_toks += r.total_tokens
            total_cost += r.estimated_cost_usd

            # By model
            if r.model_name not in by_model_raw:
                by_model_raw[r.model_name] = {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "operations_count": 0,
                }
            bm = by_model_raw[r.model_name]
            bm["prompt_tokens"] += r.prompt_tokens
            bm["completion_tokens"] += r.completion_tokens
            bm["total_tokens"] += r.total_tokens
            bm["estimated_cost_usd"] += r.estimated_cost_usd
            bm["operations_count"] += 1

            # By operation
            if r.operation_type not in by_op_raw:
                by_op_raw[r.operation_type] = {
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "count": 0,
                }
            bo = by_op_raw[r.operation_type]
            bo["total_tokens"] += r.total_tokens
            bo["estimated_cost_usd"] += r.estimated_cost_usd
            bo["count"] += 1

        by_model = {
            k: ModelConsumptionBreakdown(
                prompt_tokens=v["prompt_tokens"],
                completion_tokens=v["completion_tokens"],
                total_tokens=v["total_tokens"],
                estimated_cost_usd=round(v["estimated_cost_usd"], 4),
                operations_count=v["operations_count"],
            )
            for k, v in by_model_raw.items()
        }

        by_operation = {
            k: OperationConsumptionBreakdown(
                total_tokens=v["total_tokens"],
                estimated_cost_usd=round(v["estimated_cost_usd"], 4),
                count=v["count"],
            )
            for k, v in by_op_raw.items()
        }

        return ConsumptionSummaryResponse(
            total_prompt_tokens=total_prompt,
            total_completion_tokens=total_completion,
            total_tokens=total_toks,
            total_estimated_cost_usd=round(total_cost, 4),
            total_operations_count=len(records),
            by_model=by_model,
            by_operation=by_operation,
        )

    @classmethod
    async def get_budget_status(
        cls,
        session: AsyncSession,
    ) -> BudgetStatusResponse:
        """Retrieve current active budget status and headroom."""
        stmt = (
            select(TokenBudgetConfig)
            .where(TokenBudgetConfig.is_active.is_(True))
            .order_by(desc(TokenBudgetConfig.created_at))
            .limit(1)
        )
        budget = (await session.execute(stmt)).scalars().first()

        if not budget:
            return BudgetStatusResponse(
                budget_config=None,
                current_spend_usd=0.0,
                budget_limit_usd=0.0,
                percentage_used=0.0,
                status="NO_BUDGET_CONFIGURED",
                active_alerts_count=0,
            )

        current_spend = await cls._calculate_spend_for_period(
            session, budget.period
        )
        pct_used = (
            round((current_spend / budget.max_budget_usd) * 100.0, 2)
            if budget.max_budget_usd > 0
            else 0.0
        )

        status_label: Any = "NORMAL"
        if pct_used >= budget.critical_threshold_pct:
            status_label = "EXCEEDED"
        elif pct_used >= budget.warning_threshold_pct:
            status_label = "WARNING"

        # Count unacknowledged alerts
        alert_stmt = select(func.count(TokenAlertLog.id)).where(
            TokenAlertLog.budget_config_id == budget.id,
            TokenAlertLog.is_acknowledged.is_(False),
        )
        alert_count: int = (await session.execute(alert_stmt)).scalar() or 0

        config_dto = TokenBudgetConfigResponse(
            id=budget.id,
            name=budget.name,
            period=budget.period,
            max_budget_usd=budget.max_budget_usd,
            warning_threshold_pct=budget.warning_threshold_pct,
            critical_threshold_pct=budget.critical_threshold_pct,
            is_active=budget.is_active,
            created_at=budget.created_at,
        )

        return BudgetStatusResponse(
            budget_config=config_dto,
            current_spend_usd=current_spend,
            budget_limit_usd=budget.max_budget_usd,
            percentage_used=pct_used,
            status=status_label,
            active_alerts_count=alert_count,
        )

    @classmethod
    async def check_budget_availability(
        cls,
        session: AsyncSession,
    ) -> BudgetCheckResponse:
        """Pre-flight check to verify if system spend is within acceptable limits."""
        status = await cls.get_budget_status(session)
        if status.status == "NO_BUDGET_CONFIGURED":
            return BudgetCheckResponse(
                can_proceed=True,
                status="NORMAL",
                current_spend_usd=0.0,
                budget_limit_usd=0.0,
                percentage_used=0.0,
            )

        can_proceed = status.status != "EXCEEDED"
        warning = None
        if status.status == "WARNING":
            warning = (
                f"Aviso: alcanzado el {status.percentage_used}% del límite asignado."
            )
        elif status.status == "EXCEEDED":
            warning = (
                f"Límite excedido: {status.percentage_used}% consumido. "
                "Requiere ajustes administrativos."
            )

        check_status: Literal["NORMAL", "WARNING", "EXCEEDED"] = (
            "NORMAL" if status.status == "NORMAL" else status.status
        )

        return BudgetCheckResponse(
            can_proceed=can_proceed,
            status=check_status,
            current_spend_usd=status.current_spend_usd,
            budget_limit_usd=status.budget_limit_usd,
            percentage_used=status.percentage_used,
            warning_message=warning,
        )

    @classmethod
    async def configure_budget(
        cls,
        session: AsyncSession,
        budget_in: TokenBudgetConfigCreate,
    ) -> TokenBudgetConfig:
        """Create a new budget configuration and mark previous ones inactive."""
        if budget_in.is_active:
            # Deactivate previous budgets with the same period
            stmt = select(TokenBudgetConfig).where(
                TokenBudgetConfig.period == budget_in.period,
                TokenBudgetConfig.is_active.is_(True),
            )
            existing = (await session.execute(stmt)).scalars().all()
            for b in existing:
                b.is_active = False

        new_budget = TokenBudgetConfig(
            name=budget_in.name,
            period=budget_in.period,
            max_budget_usd=budget_in.max_budget_usd,
            warning_threshold_pct=budget_in.warning_threshold_pct,
            critical_threshold_pct=budget_in.critical_threshold_pct,
            is_active=budget_in.is_active,
        )
        session.add(new_budget)
        await session.commit()
        await session.refresh(new_budget)
        logger.info(
            "Configured new token budget '%s' (%s, $%.2f)",
            new_budget.name,
            new_budget.period,
            new_budget.max_budget_usd,
        )
        return new_budget

    @classmethod
    async def list_alerts(
        cls,
        session: AsyncSession,
        acknowledged: bool | None = None,
        limit: int = 50,
    ) -> list[TokenAlertLog]:
        """Fetch alert logs with optional filter by acknowledgment state."""
        stmt = (
            select(TokenAlertLog)
            .order_by(desc(TokenAlertLog.created_at))
            .limit(limit)
        )
        if acknowledged is not None:
            stmt = stmt.where(TokenAlertLog.is_acknowledged.is_(acknowledged))

        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def acknowledge_alert(
        cls,
        session: AsyncSession,
        alert_id: uuid.UUID,
    ) -> TokenAlertLog | None:
        """Acknowledge an active spending alert."""
        stmt = select(TokenAlertLog).where(TokenAlertLog.id == alert_id)
        alert = (await session.execute(stmt)).scalars().first()
        if not alert:
            return None

        alert.is_acknowledged = True
        await session.commit()
        await session.refresh(alert)
        logger.info("Acknowledged spending alert %s", alert.id)
        return alert
