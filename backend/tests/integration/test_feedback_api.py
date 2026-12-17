"""Integration tests for staff bug/suggestion reports and SuperAdmin-only inbox."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.seed_demo import seed_demo_data


async def _login(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


@pytest.mark.asyncio
async def test_feedback_rbac_submit_and_superadmin_only_management(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Teachers/admins can submit reports; strictly SUPERADMIN can read/update/delete them."""
    await seed_demo_data(db_session)
    await db_session.commit()

    superadmin_token = await _login(
        async_client, "superadmin@getidiomas.com", "00000001"
    )
    admin_token = await _login(async_client, "admin@getidiomas.com", "10000001")
    teacher_token = await _login(async_client, "laura@getidiomas.com", "20000002")
    student_token = await _login(async_client, "lucas@getidiomas.com", "30000001")
    parent_token = await _login(
        async_client, "maria.martin@familia.getidiomas.com", "lucasmartin"
    )

    h_super = {"Authorization": f"Bearer {superadmin_token}"}
    h_admin = {"Authorization": f"Bearer {admin_token}"}
    h_teacher = {"Authorization": f"Bearer {teacher_token}"}
    h_student = {"Authorization": f"Bearer {student_token}"}
    h_parent = {"Authorization": f"Bearer {parent_token}"}

    # 1. STUDENT and PARENT cannot submit feedback (403)
    for forbidden_headers in (h_student, h_parent):
        r = await async_client.post(
            "/api/v1/feedback",
            json={
                "report_type": "bug",
                "priority": "medium",
                "title": "No autorizado",
                "description": "Un estudiante o padre no debe poder enviar.",
            },
            headers=forbidden_headers,
        )
        assert r.status_code == 403

    # 2. TEACHER submits a bug report
    bug_resp = await async_client.post(
        "/api/v1/feedback",
        json={
            "report_type": "bug",
            "priority": "high",
            "title": "Error al recargar checklist semanal",
            "description": "Al pulsar publicar, el contador tarda unos segundos en refrescar.",
            "page_url": "/homework",
        },
        headers=h_teacher,
    )
    assert bug_resp.status_code == 201, bug_resp.text
    bug_id = bug_resp.json()["id"]
    assert bug_resp.json()["report_type"] == "bug"
    assert bug_resp.json()["status"] == "open"

    # 3. ADMIN submits a suggestion
    sug_resp = await async_client.post(
        "/api/v1/feedback",
        json={
            "report_type": "suggestion",
            "priority": "low",
            "title": "Exportar usuarios a CSV",
            "description": "Sería muy práctico poder exportar el listado de alumnos por curso.",
            "page_url": "/users",
        },
        headers=h_admin,
    )
    assert sug_resp.status_code == 201, sug_resp.text
    sug_id = sug_resp.json()["id"]

    # 4. ONLY SUPERADMIN can list, update, or delete reports (ADMIN/TEACHER/STUDENT/PARENT -> 403)
    for non_super_headers in (h_admin, h_teacher, h_student, h_parent):
        assert (
            await async_client.get("/api/v1/feedback", headers=non_super_headers)
        ).status_code == 403
        assert (
            await async_client.patch(
                f"/api/v1/feedback/{bug_id}",
                json={"status": "resolved"},
                headers=non_super_headers,
            )
        ).status_code == 403
        assert (
            await async_client.delete(
                f"/api/v1/feedback/{bug_id}",
                headers=non_super_headers,
            )
        ).status_code == 403

    # 5. SUPERADMIN views full inbox and filters
    inbox_resp = await async_client.get("/api/v1/feedback", headers=h_super)
    assert inbox_resp.status_code == 200, inbox_resp.text
    inbox = inbox_resp.json()
    assert inbox["total"] == 2
    assert inbox["open_count"] == 2
    assert inbox["bug_count"] == 1
    assert inbox["suggestion_count"] == 1

    bugs_only = await async_client.get(
        "/api/v1/feedback?report_type=bug&search=checklist",
        headers=h_super,
    )
    assert bugs_only.status_code == 200
    assert bugs_only.json()["total"] == 1
    assert bugs_only.json()["items"][0]["reporter_role"] == "teacher"
    assert bugs_only.json()["items"][0]["page_url"] == "/homework"

    # 6. SUPERADMIN resolves bug with private admin notes
    patch_resp = await async_client.patch(
        f"/api/v1/feedback/{bug_id}",
        json={
            "status": "resolved",
            "admin_notes": "Corregido en sprint actual.",
        },
        headers=h_super,
    )
    assert patch_resp.status_code == 200, patch_resp.text
    patched = patch_resp.json()
    assert patched["status"] == "resolved"
    assert patched["admin_notes"] == "Corregido en sprint actual."
    assert patched["resolved_at"] is not None

    # Open count decreased to 1
    after_resolve = (
        await async_client.get("/api/v1/feedback", headers=h_super)
    ).json()
    assert after_resolve["open_count"] == 1

    # 7. SUPERADMIN deletes suggestion
    del_resp = await async_client.delete(
        f"/api/v1/feedback/{sug_id}", headers=h_super
    )
    assert del_resp.status_code == 200
    after_del = (await async_client.get("/api/v1/feedback", headers=h_super)).json()
    assert after_del["total"] == 1
