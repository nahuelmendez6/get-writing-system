"""Integration tests for welcome emails, auto-generated passwords, and communications email copy."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import mailer
from app.core.config import settings
from app.core.security import hash_password
from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.models.academic import Course, ParentStudentLink, User, UserRole
from app.models.audit import SystemAuditLog


async def _login(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


@pytest.mark.asyncio
async def test_user_creation_auto_password_and_welcome_email_flows(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Creating users without DNI auto-generates password, emails credentials, and never leaks in GET/audit."""
    await seed_demo_data(db_session)
    await db_session.commit()

    sent_emails: list[dict[str, Any]] = []

    async def _fake_send(**kwargs: Any) -> mailer.MailSendOutcome:
        sent_emails.append(kwargs)
        return mailer.MailSendOutcome(sent=True, channel="smtp", detail="OK")

    monkeypatch.setattr(
        "app.core.welcome_email.send_plain_text_email_async", _fake_send
    )

    admin_token = await _login(async_client, "admin@getidiomas.com", "10000001")
    h_admin = {"Authorization": f"Bearer {admin_token}"}
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    # 1. Create TEACHER without DNI -> auto-generates password and emails credentials
    t_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Clara",
            "full_name": "Clara Vega",
            "email": "clara.vega@getidiomas.test",
            "role": "teacher",
            "course_ids": [str(course.id)],
        },
        headers=h_admin,
    )
    assert t_resp.status_code == 201, t_resp.text
    t_data = t_resp.json()
    t_creds = t_data["credentials_delivery"]
    assert t_creds["email_sent"] is True
    assert t_creds["delivery_channel"] == "smtp"
    assert t_creds["password_auto_generated"] is True
    assert t_creds["login_email"] == "clara.vega@getidiomas.test"
    auto_pw = t_creds["initial_password"]
    assert isinstance(auto_pw, str) and len(auto_pw) >= 8
    assert t_data["generated_initial_password_hint"] == auto_pw

    # Welcome email actually contained email + generated password
    assert len(sent_emails) == 1
    assert sent_emails[0]["recipient_email"] == "clara.vega@getidiomas.test"
    assert auto_pw in sent_emails[0]["body"]

    # New teacher can immediately log in using the auto-generated password
    await _login(async_client, "clara.vega@getidiomas.test", auto_pw)

    # 2. Create STUDENT with email and WITHOUT DNI -> gets auto password + access code + welcome email
    s_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Pablo",
            "full_name": "Pablo Torres",
            "email": "pablo.torres@getidiomas.test",
            "role": "student",
            "course_ids": [str(course.id)],
        },
        headers=h_admin,
    )
    assert s_resp.status_code == 201, s_resp.text
    s_data = s_resp.json()
    s_creds = s_data["credentials_delivery"]
    assert s_creds["email_sent"] is True
    assert s_creds["password_auto_generated"] is True
    assert s_creds["student_access_code"] == s_data["student_access_code"]
    student_pw = s_creds["initial_password"]
    assert isinstance(student_pw, str) and len(student_pw) >= 8

    # Student can log in with email + auto password AND with student code
    await _login(async_client, "pablo.torres@getidiomas.test", student_pw)
    code_resp = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": s_data["student_access_code"]},
    )
    assert code_resp.status_code == 200

    # 3. Create STUDENT without email + inline parent -> inline parent receives welcome email
    sent_emails.clear()
    sp_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Nora",
            "full_name": "Nora Díaz",
            "role": "student",
            "course_ids": [str(course.id)],
            "parent_assignment": {
                "create_parent": {
                    "first_name": "Luis",
                    "full_name": "Luis Díaz",
                    "email": "luis.diaz@familia.getidiomas.test",
                    "relationship_label": "Padre",
                }
            },
        },
        headers=h_admin,
    )
    assert sp_resp.status_code == 201, sp_resp.text
    sp_data = sp_resp.json()
    assert sp_data["credentials_delivery"]["delivery_channel"] == "no_recipient_email"
    assert sp_data["inline_parent_credentials"]["email_sent"] is True
    assert (
        sp_data["inline_parent_credentials"]["email"]
        == "luis.diaz@familia.getidiomas.test"
    )
    assert sp_data["inline_parent_credentials"]["initial_password"] == "noradiaz"
    assert len(sent_emails) == 1
    assert sent_emails[0]["recipient_email"] == "luis.diaz@familia.getidiomas.test"
    assert "noradiaz" in sent_emails[0]["body"]

    # 4. Create PARENT without children and without DNI -> auto password + welcome email
    sent_emails.clear()
    p_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Marta",
            "full_name": "Marta Gil",
            "email": "marta.gil@familia.getidiomas.test",
            "role": "parent",
        },
        headers=h_admin,
    )
    assert p_resp.status_code == 201, p_resp.text
    p_pw = p_resp.json()["credentials_delivery"]["initial_password"]
    assert p_resp.json()["credentials_delivery"]["password_auto_generated"] is True
    await _login(async_client, "marta.gil@familia.getidiomas.test", p_pw)

    # 5. Security invariant: GET /api/v1/users and audit logs NEVER expose passwords
    list_resp = await async_client.get("/api/v1/users", headers=h_admin)
    assert list_resp.status_code == 200
    raw_list = list_resp.text
    assert auto_pw not in raw_list
    assert student_pw not in raw_list
    for row in list_resp.json():
        assert row["credentials_delivery"] is None
        assert row["inline_parent_credentials"] is None

    audit_rows = list((await db_session.execute(select(SystemAuditLog))).scalars().all())
    for log in audit_rows:
        assert auto_pw not in log.message
        assert student_pw not in log.message
        assert "clara.vega@getidiomas.test" not in log.message


@pytest.mark.asyncio
async def test_user_creation_succeeds_even_on_smtp_error(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SMTP delivery failure must never abort user creation."""
    await seed_demo_data(db_session)
    await db_session.commit()

    async def _failing_send(**_kwargs: Any) -> mailer.MailSendOutcome:
        return mailer.MailSendOutcome(
            sent=False,
            channel="smtp_error",
            detail="SMTP error",
        )

    monkeypatch.setattr(
        "app.core.welcome_email.send_plain_text_email_async", _failing_send
    )

    admin_token = await _login(async_client, "admin@getidiomas.com", "10000001")
    resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Diego",
            "full_name": "Diego Sanz",
            "email": "diego.sanz@getidiomas.test",
            "role": "teacher",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 201, resp.text
    creds = resp.json()["credentials_delivery"]
    assert creds["email_sent"] is False
    assert creds["delivery_channel"] == "smtp_error"
    assert creds["initial_password"] in creds["shareable_message"]


@pytest.mark.asyncio
async def test_communications_send_email_copy_respects_privacy_and_roles(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify send_email_copy sends to group parents, private parent only, and course teacher."""
    await seed_demo_data(db_session)
    mia = (
        await db_session.execute(
            select(User).where(User.email == "mia@getidiomas.com")
        )
    ).scalar_one()
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    parent_b = User(
        email="ana.romero@familia.getidiomas.com",
        first_name="Ana",
        full_name="Ana Romero",
        password_hash=hash_password("miaromero"),
        role=UserRole.PARENT,
        is_active=True,
    )
    db_session.add(parent_b)
    await db_session.flush()
    db_session.add(
        ParentStudentLink(
            parent_id=parent_b.id,
            student_id=mia.id,
            relationship_label="Madre",
        )
    )
    await db_session.commit()

    parent_a = (
        await db_session.execute(
            select(User).where(User.email == "maria.martin@familia.getidiomas.com")
        )
    ).scalar_one()

    teacher_token = await _login(async_client, "laura@getidiomas.com", "20000002")
    parent_a_token = await _login(
        async_client, "maria.martin@familia.getidiomas.com", "lucasmartin"
    )
    h_teacher = {"Authorization": f"Bearer {teacher_token}"}
    h_pa = {"Authorization": f"Bearer {parent_a_token}"}

    sent_emails: list[dict[str, Any]] = []

    async def _fake_send(**kwargs: Any) -> mailer.MailSendOutcome:
        sent_emails.append(kwargs)
        return mailer.MailSendOutcome(sent=True, channel="smtp", detail="OK")

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(
        "app.communications.service.send_plain_text_email_async", _fake_send
    )

    # 1. Group broadcast with send_email_copy=True -> emails BOTH parents
    grp = await async_client.post(
        "/api/v1/communications/threads",
        json={
            "course_id": str(course.id),
            "scope": "course_group",
            "subject": "Excursión viernes",
            "body": "Traed autorización firmada.",
            "send_email_copy": True,
        },
        headers=h_teacher,
    )
    assert grp.status_code == 201, grp.text
    delivery = grp.json()["email_delivery"]
    assert delivery["requested"] is True
    assert delivery["sent_count"] == 2
    assert delivery["delivery_channel"] == "smtp"
    assert {e["recipient_email"] for e in sent_emails} == {
        "maria.martin@familia.getidiomas.com",
        "ana.romero@familia.getidiomas.com",
    }

    thread_id = grp.json()["id"]

    # 2. Teacher private reply to Parent A with send_email_copy=True -> ONLY Parent A receives email!
    sent_emails.clear()
    priv = await async_client.post(
        f"/api/v1/communications/threads/{thread_id}/messages",
        json={
            "body": "Nota privada solo para María sobre Lucas.",
            "visible_to_parent_id": str(parent_a.id),
            "send_email_copy": True,
        },
        headers=h_teacher,
    )
    assert priv.status_code == 201, priv.text
    assert priv.json()["email_delivery"]["sent_count"] == 1
    assert [e["recipient_email"] for e in sent_emails] == [
        "maria.martin@familia.getidiomas.com"
    ]
    assert "[Privado]" in sent_emails[0]["subject"]

    # 3. Parent A replies with send_email_copy=True -> teacher Laura receives copy
    sent_emails.clear()
    p_reply = await async_client.post(
        f"/api/v1/communications/threads/{thread_id}/messages",
        json={
            "body": "Perfecto Laura, mañana llevo la autorización.",
            "send_email_copy": True,
        },
        headers=h_pa,
    )
    assert p_reply.status_code == 201, p_reply.text
    assert p_reply.json()["email_delivery"]["sent_count"] == 1
    assert [e["recipient_email"] for e in sent_emails] == ["laura@getidiomas.com"]

    # 4. Unconfigured SMTP -> still saves message and reports smtp_unconfigured
    sent_emails.clear()
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    unconf = await async_client.post(
        f"/api/v1/communications/threads/{thread_id}/messages",
        json={"body": "Otro aviso", "send_email_copy": True},
        headers=h_teacher,
    )
    assert unconf.status_code == 201
    assert unconf.json()["email_delivery"]["delivery_channel"] == "smtp_unconfigured"
    assert len(sent_emails) == 0
