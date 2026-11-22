import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.consumption import (
    ConsumptionManager,
    compute_fallback_cost,
)
from app.schemas.consumption import (
    TokenBudgetConfigCreate,
    TokenUsageCreate,
)


@pytest.mark.asyncio
async def test_compute_fallback_cost() -> None:
    """Test cost calculation with fallback rate cards."""
    # gpt-4o: 2.50 in / 10.00 out per 1M
    cost = compute_fallback_cost(1000, 500, "gpt-4o")
    expected = (1000 / 1e6) * 2.50 + (500 / 1e6) * 10.00
    assert cost == pytest.approx(expected, rel=1e-4)

    # mock: 0.0
    mock_cost = compute_fallback_cost(10000, 5000, "mock")
    assert mock_cost == 0.0


@pytest.mark.asyncio
async def test_token_usage_record_crud(db_session: AsyncSession) -> None:
    """Test inserting and querying TokenUsageRecord."""
    sub_id = str(uuid.uuid4())
    usage_in = TokenUsageCreate(
        submission_id=sub_id,
        operation_type="writing_evaluation",
        provider="openai",
        model_name="gpt-4o",
        prompt_tokens=450,
        completion_tokens=250,
        metadata_json={"level": "C1", "text_type": "essay"},
    )
    record = await ConsumptionManager.record_usage(db_session, usage_in)

    assert isinstance(record.id, uuid.UUID)
    assert record.submission_id == sub_id
    assert record.prompt_tokens == 450
    assert record.completion_tokens == 250
    assert record.total_tokens == 700
    assert record.estimated_cost_usd > 0.0
    assert record.metadata_json["level"] == "C1"


@pytest.mark.asyncio
async def test_budget_threshold_warning_and_critical_alerts(
    db_session: AsyncSession,
) -> None:
    """Test that breaching soft and hard thresholds triggers TokenAlertLog."""
    # 1. Configure a small budget of $1.00 (warning 80% = $0.80, critical 100% = $1.00)
    budget_in = TokenBudgetConfigCreate(
        name="test_budget",
        period="monthly",
        max_budget_usd=1.00,
        warning_threshold_pct=80.0,
        critical_threshold_pct=100.0,
        is_active=True,
    )
    budget = await ConsumptionManager.configure_budget(db_session, budget_in)
    assert budget.is_active is True

    # 2. Record usage below warning threshold ($0.50)
    usage_low = TokenUsageCreate(
        operation_type="writing_evaluation",
        model_name="gpt-4o",
        prompt_tokens=100,
        completion_tokens=100,
        estimated_cost_usd=0.50,
    )
    await ConsumptionManager.record_usage(db_session, usage_low)

    status_low = await ConsumptionManager.get_budget_status(db_session)
    assert status_low.status == "NORMAL"
    assert status_low.percentage_used == 50.0
    assert status_low.active_alerts_count == 0

    # 3. Record usage pushing to warning threshold ($0.50 + $0.35 = $0.85 -> 85%)
    usage_warn = TokenUsageCreate(
        operation_type="writing_evaluation",
        model_name="gpt-4o",
        prompt_tokens=100,
        completion_tokens=100,
        estimated_cost_usd=0.35,
    )
    await ConsumptionManager.record_usage(db_session, usage_warn)

    status_warn = await ConsumptionManager.get_budget_status(db_session)
    assert status_warn.status == "WARNING"
    assert status_warn.percentage_used == 85.0
    assert status_warn.active_alerts_count == 1

    alerts = await ConsumptionManager.list_alerts(db_session)
    assert len(alerts) == 1
    assert alerts[0].alert_level == "WARNING"

    # 4. Record usage pushing past critical limit ($0.85 + $0.20 = $1.05 -> 105%)
    usage_crit = TokenUsageCreate(
        operation_type="writing_evaluation",
        model_name="gpt-4o",
        prompt_tokens=100,
        completion_tokens=100,
        estimated_cost_usd=0.20,
    )
    await ConsumptionManager.record_usage(db_session, usage_crit)

    status_crit = await ConsumptionManager.get_budget_status(db_session)
    assert status_crit.status == "EXCEEDED"
    assert status_crit.percentage_used == 105.0

    check = await ConsumptionManager.check_budget_availability(db_session)
    assert check.can_proceed is False
    assert check.status == "EXCEEDED"

    # 5. Acknowledge alert
    ack_alert = await ConsumptionManager.acknowledge_alert(db_session, alerts[0].id)
    assert ack_alert is not None
    assert ack_alert.is_acknowledged is True


@pytest.mark.asyncio
async def test_consumption_summary_breakdowns(db_session: AsyncSession) -> None:
    """Test multi-model and multi-operation aggregation in consumption summary."""
    await ConsumptionManager.record_usage(
        db_session,
        TokenUsageCreate(
            operation_type="writing_evaluation",
            model_name="gpt-4o",
            prompt_tokens=1000,
            completion_tokens=500,
            estimated_cost_usd=0.0075,
        ),
    )
    await ConsumptionManager.record_usage(
        db_session,
        TokenUsageCreate(
            operation_type="ai_detection",
            model_name="gpt-4o-mini",
            prompt_tokens=300,
            completion_tokens=50,
            estimated_cost_usd=0.0001,
        ),
    )

    summary = await ConsumptionManager.get_summary(db_session)
    assert summary.total_prompt_tokens == 1300
    assert summary.total_completion_tokens == 550
    assert summary.total_tokens == 1850
    assert summary.total_operations_count == 2
    assert "gpt-4o" in summary.by_model
    assert "gpt-4o-mini" in summary.by_model
    assert "writing_evaluation" in summary.by_operation
    assert "ai_detection" in summary.by_operation
