"""Integration tests for Phase 2 (anti-inertia & Spanish hints) & Phase 3 (individual reinforcement)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.core.student_code import student_login_rate_limiter
from app.homework.ai_client import HomeworkAIServiceClient, HomeworkAIServiceError
from app.homework.models import CurriculumItem, StudentConceptMastery
from app.models.academic import Course, User


async def _offline_ai_generate_pack(self, payload):  # type: ignore[no-untyped-def]
    raise HomeworkAIServiceError("offline deterministic test stub")


async def _login_email(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


@pytest.mark.asyncio
async def test_teacher_sends_individual_reinforcement_and_student_solves_with_anti_inertia(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify targeted reinforcement delivery, isolation, Spanish Step 3 explanation, and SRS update."""
    monkeypatch.setattr(
        HomeworkAIServiceClient, "generate_pack", _offline_ai_generate_pack
    )
    student_login_rate_limiter.reset()
    await seed_demo_data(db_session)
    await db_session.commit()

    teacher_token = await _login_email(async_client, "laura@getidiomas.com", "20000002")
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()
    lucas = (
        await db_session.execute(
            select(User).where(User.email == "lucas@getidiomas.com")
        )
    ).scalar_one()
    mia = (
        await db_session.execute(
            select(User).where(User.email == "mia@getidiomas.com")
        )
    ).scalar_one()
    item = (await db_session.execute(select(CurriculumItem).limit(1))).scalar_one()

    # 1. Teacher sends 2-exercise individual reinforcement to Lucas only
    create_resp = await async_client.post(
        f"/api/v1/homework/courses/{course.id}/students/{lucas.id}/reinforcements",
        json={
            "curriculum_item_ids": [str(item.id)],
            "exercise_count": 2,
            "teacher_note": "Repasamos este tema con calma esta semana.",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    reinf = create_resp.json()
    assert reinf["student_id"] == str(lucas.id)
    assert reinf["exercise_count"] == 2
    assert reinf["teacher_note"] == "Repasamos este tema con calma esta semana."

    # 2. Teacher can list Lucas's reinforcements
    list_resp = await async_client.get(
        f"/api/v1/homework/courses/{course.id}/students/{lucas.id}/reinforcements",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # 3. Lucas logs in with his code and sees his reinforcement pack (even with no weekly log!)
    lucas_login = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": "GET3-LUCAS-01"},
    )
    assert lucas_login.status_code == 200
    lucas_token = str(lucas_login.json()["access_token"])

    sess_resp = await async_client.get(
        "/api/v1/homework/my-session",
        headers={"Authorization": f"Bearer {lucas_token}"},
    )
    assert sess_resp.status_code == 200, sess_resp.text
    sess = sess_resp.json()
    assert sess["hint_language"] == "es"
    assert len(sess["reinforcement_packs"]) == 1
    active_pack = sess["active_pack"]
    assert active_pack["id"] == reinf["id"]
    assert active_pack["pack_type"] == "reinforcement"
    assert active_pack["teacher_note"] == "Repasamos este tema con calma esta semana."
    assert len(active_pack["exercises"]) == 2
    assert len(active_pack["exercises"][0]["options"]) == 4

    # 4. Mia does NOT receive Lucas's individual reinforcement
    mia_login = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": "GET3-MIA-01"},
    )
    mia_token = str(mia_login.json()["access_token"])
    mia_sess = await async_client.get(
        "/api/v1/homework/my-session",
        headers={"Authorization": f"Bearer {mia_token}"},
    )
    assert mia_sess.status_code == 404

    # 5. Exercise 1: fast wrong attempt (<2000ms) triggers inertia warning + Spanish hint
    ex1 = active_pack["exercises"][0]
    att1 = await async_client.post(
        "/api/v1/homework/my-session/answer",
        json={
            "pack_id": active_pack["id"],
            "exercise_id": ex1["exercise_id"],
            "answer": {"selected_option_index": 1},
            "response_time_ms": 650,
        },
        headers={"Authorization": f"Bearer {lucas_token}"},
    )
    assert att1.status_code == 200, att1.text
    a1 = att1.json()
    assert a1["is_correct"] is False
    assert a1["allow_retry"] is True
    assert a1["is_inertia_warning"] is True
    assert a1["hint"] is not None
    assert a1["correct_answer"] is None

    # 6. Exercise 1 Attempt 2 fails -> Step 3 system explanation in Spanish
    att2 = await async_client.post(
        "/api/v1/homework/my-session/answer",
        json={
            "pack_id": active_pack["id"],
            "exercise_id": ex1["exercise_id"],
            "answer": {"selected_option_index": 2},
            "response_time_ms": 4500,
        },
        headers={"Authorization": f"Bearer {lucas_token}"},
    )
    assert att2.status_code == 200, att2.text
    a2 = att2.json()
    assert a2["is_correct"] is False
    assert a2["allow_retry"] is False
    assert a2["is_inertia_warning"] is False
    assert a2["explanation"] is not None
    assert a2["system_message"] is not None
    assert "Mensaje del sistema" in a2["system_message"]
    assert a2["correct_answer"] is not None

    # 7. Exercise 2 solved right on attempt 1 -> completes pack & updates SRS mastery
    ex2 = active_pack["exercises"][1]
    att3 = await async_client.post(
        "/api/v1/homework/my-session/answer",
        json={
            "pack_id": active_pack["id"],
            "exercise_id": ex2["exercise_id"],
            "answer": {"selected_option_index": 0},
            "response_time_ms": 3800,
        },
        headers={"Authorization": f"Bearer {lucas_token}"},
    )
    assert att3.status_code == 200, att3.text
    assert att3.json()["is_correct"] is True
    assert att3.json()["pack_completed"] is True

    mastery = (
        await db_session.execute(
            select(StudentConceptMastery).where(
                StudentConceptMastery.student_id == lucas.id,
                StudentConceptMastery.curriculum_item_id == item.id,
            )
        )
    ).scalar_one_or_none()
    assert mastery is not None
    assert mastery.total_attempts >= 2
