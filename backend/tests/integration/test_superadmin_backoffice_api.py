"""Integration tests for SuperAdmin role, RBAC hardening, and /api/v1/admin/*."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.security import create_access_token, hash_password
from app.core.student_code import email_login_rate_limiter
from app.models.academic import User, UserRole
from app.models.audit import AuditLogLevel


async def _seed_role_users(db: AsyncSession) -> dict[str, User]:
    users = {
        "superadmin": User(
            email="superadmin@getidiomas.com",
            first_name="SuperAdmin",
            full_name="Administrador General",
            password_hash=hash_password("00000001"),
            role=UserRole.SUPERADMIN,
            is_active=True,
        ),
        "admin": User(
            email="admin@getidiomas.com",
            first_name="Dirección",
            full_name="Dirección Academia",
            password_hash=hash_password("10000001"),
            role=UserRole.ADMIN,
            is_active=True,
        ),
        "teacher": User(
            email="teacher@getidiomas.com",
            first_name="Laura",
            full_name="Laura Gómez",
            password_hash=hash_password("20000002"),
            role=UserRole.TEACHER,
            is_active=True,
        ),
    }
    for u in users.values():
        db.add(u)
    await db.commit()
    return users


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(user_id=user.id, role=user.role)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_backoffice_endpoints_strictly_require_superadmin(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Only SUPERADMIN can call /api/v1/admin/* endpoints."""
    users = await _seed_role_users(db_session)

    for path in (
        "/api/v1/admin/overview",
        "/api/v1/admin/health",
        "/api/v1/admin/audit-logs",
        "/api/v1/admin/tasks",
    ):
        assert (await async_client.get(path)).status_code == 401
        assert (
            await async_client.get(path, headers=_auth_header(users["admin"]))
        ).status_code == 403
        assert (
            await async_client.get(path, headers=_auth_header(users["teacher"]))
        ).status_code == 403
        assert (
            await async_client.get(path, headers=_auth_header(users["superadmin"]))
        ).status_code == 200


@pytest.mark.asyncio
async def test_admin_cannot_escalate_or_touch_superadmin(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Regular ADMIN cannot create, modify, promote to, or deactivate a SUPERADMIN."""
    users = await _seed_role_users(db_session)
    admin_headers = _auth_header(users["admin"])
    sa_id = str(users["superadmin"].id)

    # 1. Cannot create a superadmin
    create_res = await async_client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "first_name": "Rogue",
            "full_name": "Rogue SuperAdmin",
            "email": "rogue@getidiomas.com",
            "dni": "99999999",
            "role": "superadmin",
        },
    )
    assert create_res.status_code == 403

    # 2. Cannot edit an existing superadmin
    patch_sa_res = await async_client.patch(
        f"/api/v1/users/{sa_id}",
        headers=admin_headers,
        json={"first_name": "Hacked"},
    )
    assert patch_sa_res.status_code == 403

    # 3. Cannot promote a teacher to superadmin
    promote_res = await async_client.patch(
        f"/api/v1/users/{users['teacher'].id}",
        headers=admin_headers,
        json={"role": "superadmin"},
    )
    assert promote_res.status_code == 403

    # 4. Cannot deactivate a superadmin
    delete_res = await async_client.delete(
        f"/api/v1/users/{sa_id}",
        headers=admin_headers,
    )
    assert delete_res.status_code == 403


@pytest.mark.asyncio
async def test_superadmin_overview_health_and_audit_logs(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify overview KPIs, deep health probe, audit log sanitization & filtering."""
    email_login_rate_limiter.reset()
    users = await _seed_role_users(db_session)
    sa_headers = _auth_header(users["superadmin"])

    # Trigger login audit events (failed + success)
    bad_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@getidiomas.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    good_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@getidiomas.com", "password": "00000001"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["role"] == "superadmin"

    # Record an error audit event containing sensitive keys to verify sanitization
    await record_audit_event(
        db_session,
        category="system",
        action="system.test_error",
        message="Error de prueba para auditoría",
        level=AuditLogLevel.ERROR,
        actor_user_id=users["superadmin"].id,
        actor_role="superadmin",
        details={
            "password": "plain-secret-value",
            "api_key": "sk-12345",
            "safe_info": "ok",
        },
        commit=True,
    )

    # 1. Overview
    ov_res = await async_client.get("/api/v1/admin/overview", headers=sa_headers)
    assert ov_res.status_code == 200
    ov = ov_res.json()
    assert ov["users"]["superadmin"] == 1
    assert ov["users"]["admin"] == 1
    assert ov["users"]["teacher"] == 1
    assert ov["users"]["total"] == 3
    assert ov["recent_error_count_24h"] >= 1
    assert "total_estimated_cost_usd" in ov["consumption_summary"]
    assert "status" in ov["budget_status"]

    # 2. Deep health check
    health_res = await async_client.get("/api/v1/admin/health", headers=sa_headers)
    assert health_res.status_code == 200
    health = health_res.json()
    services = {s["name"]: s for s in health["services"]}
    assert services["PostgreSQL / Database"]["status"] == "healthy"
    assert services["PostgreSQL / Database"]["latency_ms"] is not None

    # 3. Audit logs filtering + secret redaction
    err_logs_res = await async_client.get(
        "/api/v1/admin/audit-logs?level=ERROR&category=system",
        headers=sa_headers,
    )
    assert err_logs_res.status_code == 200
    err_data = err_logs_res.json()
    assert err_data["total"] == 1
    item = err_data["items"][0]
    assert item["action"] == "system.test_error"
    assert item["actor_name"] == "Administrador General"
    assert item["details_json"]["password"] == "[redacted]"
    assert item["details_json"]["api_key"] == "[redacted]"
    assert item["details_json"]["safe_info"] == "ok"


@pytest.mark.asyncio
async def test_superadmin_manual_celery_task_trigger(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """SuperAdmin can trigger allowlisted tasks and trigger is audited."""
    users = await _seed_role_users(db_session)
    sa_headers = _auth_header(users["superadmin"])

    tasks_res = await async_client.get("/api/v1/admin/tasks", headers=sa_headers)
    assert tasks_res.status_code == 200
    task_keys = {t["task_key"] for t in tasks_res.json()}
    assert {
        "nightly_packs",
        "alerts_midweek",
        "alerts_end_of_week",
        "sunday_family_summaries",
    }.issubset(task_keys)

    # Disallow unknown task keys via Pydantic Literal validation
    bad_res = await async_client.post(
        "/api/v1/admin/tasks/trigger",
        headers=sa_headers,
        json={"task_key": "arbitrary_dangerous_task"},
    )
    assert bad_res.status_code == 422

    # Mock Celery dispatch so test doesn't require a live Redis server
    with patch(
        "app.api.v1.endpoints.admin._dispatch_manual_task",
        return_value=SimpleNamespace(id="celery-task-123"),
    ):
        trig_res = await async_client.post(
            "/api/v1/admin/tasks/trigger",
            headers=sa_headers,
            json={"task_key": "alerts_midweek"},
        )
    assert trig_res.status_code == 200
    body = trig_res.json()
    assert body["status"] == "queued"
    assert body["celery_task_id"] == "celery-task-123"

    # Verify audit event was persisted
    audit_res = await async_client.get(
        "/api/v1/admin/audit-logs?category=celery",
        headers=sa_headers,
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] >= 1
    assert audit_res.json()["items"][0]["action"] == "celery.task_triggered"
