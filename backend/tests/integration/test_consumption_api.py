import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.academic import User, UserRole


async def _make_superadmin_headers(db_session: AsyncSession) -> dict[str, str]:
    user = User(
        email=f"sa-{uuid.uuid4().hex[:8]}@getidiomas.com",
        first_name="SuperAdmin",
        full_name="SuperAdmin Test",
        password_hash=hash_password("00000001"),
        role=UserRole.SUPERADMIN,
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    token = create_access_token(user_id=user.id, role=user.role)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_consumption_endpoints_require_superadmin(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Unauthenticated and non-superadmin callers must be rejected."""
    unauth = await async_client.get("/api/v1/consumption/summary")
    assert unauth.status_code == 401

    regular_admin = User(
        email="dir-test@getidiomas.com",
        first_name="Dirección",
        full_name="Dirección Academia",
        password_hash=hash_password("10000001"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(regular_admin)
    await db_session.commit()
    admin_token = create_access_token(user_id=regular_admin.id, role=regular_admin.role)

    forbidden = await async_client.get(
        "/api/v1/consumption/summary",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_record_token_usage_endpoint(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Test POST /api/v1/consumption/records."""
    headers = await _make_superadmin_headers(db_session)
    sub_id = str(uuid.uuid4())
    payload = {
        "submission_id": sub_id,
        "operation_type": "writing_evaluation",
        "provider": "openai",
        "model_name": "gpt-4o",
        "prompt_tokens": 1200,
        "completion_tokens": 600,
        "estimated_cost_usd": 0.009,
        "metadata_json": {"level": "B2"},
    }
    response = await async_client.post(
        "/api/v1/consumption/records", json=payload, headers=headers
    )
    assert response.status_code == 201
    data = response.json()
    assert data["submission_id"] == sub_id
    assert data["prompt_tokens"] == 1200
    assert data["completion_tokens"] == 600
    assert data["total_tokens"] == 1800
    assert data["estimated_cost_usd"] == 0.009
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_list_records_and_summary_endpoints(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Test GET /api/v1/consumption/records and GET /api/v1/consumption/summary."""
    headers = await _make_superadmin_headers(db_session)
    # Insert two records
    await async_client.post(
        "/api/v1/consumption/records",
        headers=headers,
        json={
            "operation_type": "writing_evaluation",
            "model_name": "gpt-4o",
            "prompt_tokens": 500,
            "completion_tokens": 200,
            "estimated_cost_usd": 0.003,
        },
    )
    await async_client.post(
        "/api/v1/consumption/records",
        headers=headers,
        json={
            "operation_type": "ocr_transcription",
            "model_name": "gpt-4o",
            "prompt_tokens": 800,
            "completion_tokens": 100,
            "estimated_cost_usd": 0.003,
        },
    )

    # 1. List records
    list_res = await async_client.get(
        "/api/v1/consumption/records?limit=10", headers=headers
    )
    assert list_res.status_code == 200
    records = list_res.json()
    assert len(records) >= 2

    # 2. Summary
    sum_res = await async_client.get("/api/v1/consumption/summary", headers=headers)
    assert sum_res.status_code == 200
    summary = sum_res.json()
    assert summary["total_prompt_tokens"] >= 1300
    assert summary["total_completion_tokens"] >= 300
    assert summary["total_tokens"] >= 1600
    assert summary["total_estimated_cost_usd"] >= 0.006
    assert "gpt-4o" in summary["by_model"]
    assert "writing_evaluation" in summary["by_operation"]
    assert "ocr_transcription" in summary["by_operation"]


@pytest.mark.asyncio
async def test_budget_flow_and_alerts_api(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Test budget configuration, spend monitoring, alerts, and pre-flight check."""
    headers = await _make_superadmin_headers(db_session)
    # 1. Initially no budget
    init_status = await async_client.get("/api/v1/consumption/budget", headers=headers)
    assert init_status.status_code == 200
    assert init_status.json()["status"] == "NO_BUDGET_CONFIGURED"

    # Pre-flight check before budget
    check_init = await async_client.get("/api/v1/consumption/check", headers=headers)
    assert check_init.status_code == 200
    assert check_init.json()["can_proceed"] is True

    # 2. Configure budget ($2.00, warning 80% = $1.60, critical 100% = $2.00)
    budget_payload = {
        "name": "pilot_monthly_budget",
        "period": "monthly",
        "max_budget_usd": 2.00,
        "warning_threshold_pct": 80.0,
        "critical_threshold_pct": 100.0,
        "is_active": True,
    }
    cfg_res = await async_client.post(
        "/api/v1/consumption/budget", json=budget_payload, headers=headers
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["name"] == "pilot_monthly_budget"

    # 3. Record consumption below threshold ($1.00)
    await async_client.post(
        "/api/v1/consumption/records",
        headers=headers,
        json={
            "operation_type": "writing_evaluation",
            "model_name": "gpt-4o",
            "prompt_tokens": 100,
            "completion_tokens": 100,
            "estimated_cost_usd": 1.00,
        },
    )

    budget_res = await async_client.get("/api/v1/consumption/budget", headers=headers)
    assert budget_res.status_code == 200
    assert budget_res.json()["status"] == "NORMAL"
    assert budget_res.json()["percentage_used"] == 50.0

    # 4. Record consumption to trigger WARNING ($1.00 + $0.70 = $1.70 -> 85%)
    await async_client.post(
        "/api/v1/consumption/records",
        headers=headers,
        json={
            "operation_type": "writing_evaluation",
            "model_name": "gpt-4o",
            "prompt_tokens": 100,
            "completion_tokens": 100,
            "estimated_cost_usd": 0.70,
        },
    )

    budget_warn = await async_client.get("/api/v1/consumption/budget", headers=headers)
    assert budget_warn.status_code == 200
    assert budget_warn.json()["status"] == "WARNING"

    alerts_res = await async_client.get("/api/v1/consumption/alerts", headers=headers)
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()
    assert len(alerts) >= 1
    alert_id = alerts[0]["id"]
    assert alerts[0]["alert_level"] == "WARNING"

    # Pre-flight check on WARNING still allows proceeding
    check_warn = await async_client.get("/api/v1/consumption/check", headers=headers)
    assert check_warn.status_code == 200
    assert check_warn.json()["can_proceed"] is True
    assert check_warn.json()["status"] == "WARNING"

    # 5. Record consumption to trigger CRITICAL ($1.70 + $0.50 = $2.20 -> 110%)
    await async_client.post(
        "/api/v1/consumption/records",
        headers=headers,
        json={
            "operation_type": "writing_evaluation",
            "model_name": "gpt-4o",
            "prompt_tokens": 100,
            "completion_tokens": 100,
            "estimated_cost_usd": 0.50,
        },
    )

    budget_crit = await async_client.get("/api/v1/consumption/budget", headers=headers)
    assert budget_crit.status_code == 200
    assert budget_crit.json()["status"] == "EXCEEDED"

    # Pre-flight check on EXCEEDED blocks proceeding
    check_crit = await async_client.get("/api/v1/consumption/check", headers=headers)
    assert check_crit.status_code == 200
    assert check_crit.json()["can_proceed"] is False
    assert check_crit.json()["status"] == "EXCEEDED"

    # 6. Acknowledge alert
    ack_res = await async_client.post(
        f"/api/v1/consumption/alerts/{alert_id}/acknowledge", headers=headers
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["is_acknowledged"] is True
