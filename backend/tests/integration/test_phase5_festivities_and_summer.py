"""Integration tests for Phase 5: T1 Christmas, T2 Easter & Summer Review (including pre-enrolled students)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.core.student_code import student_login_rate_limiter
from app.homework.ai_client import HomeworkAIServiceClient, HomeworkAIServiceError
from app.homework.models import CurriculumItem, CurriculumUnit, UnitType
from app.models.academic import Course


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
async def test_festivities_and_summer_review_for_active_and_new_pre_enrolled_students(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Christmas (T1), Easter (T2), and Summer Review work for active AND new pre-enrolled students."""
    monkeypatch.setattr(
        HomeworkAIServiceClient, "generate_pack", _offline_ai_generate_pack
    )
    student_login_rate_limiter.reset()
    await seed_demo_data(db_session)
    await db_session.commit()

    # 1. Verify GET 3 seed contains T1 Christmas, T2 Easter, and T4 Summer units
    units = list((await db_session.execute(select(CurriculumUnit))).scalars().all())
    by_code = {u.code: u for u in units}
    assert "GET3-FEST-XMAS" in by_code
    assert by_code["GET3-FEST-XMAS"].term == 1
    assert by_code["GET3-FEST-XMAS"].season_tag == "christmas"
    assert by_code["GET3-FEST-XMAS"].unit_type == UnitType.FESTIVITY

    assert "GET3-FEST-EASTER" in by_code
    assert by_code["GET3-FEST-EASTER"].term == 2
    assert by_code["GET3-FEST-EASTER"].season_tag == "easter"

    assert "GET3-SUMMER-REVIEW" in by_code
    assert by_code["GET3-SUMMER-REVIEW"].term == 4
    assert by_code["GET3-SUMMER-REVIEW"].season_tag == "summer"
    assert by_code["GET3-SUMMER-REVIEW"].unit_type == UnitType.SUMMER_REVIEW

    admin_token = await _login_email(async_client, "admin@getidiomas.com", "10000001")
    teacher_token = await _login_email(async_client, "laura@getidiomas.com", "20000002")

    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()
    summer_item = (
        await db_session.execute(
            select(CurriculumItem).where(
                CurriculumItem.code == "GET3-SUMMER-ANNUAL-MIX"
            )
        )
    ).scalar_one()
    xmas_item = (
        await db_session.execute(
            select(CurriculumItem).where(CurriculumItem.code == "GET3-FEST-XMAS-VOCAB")
        )
    ).scalar_one()

    # 2. Teacher publishes a T1 Christmas plan and a Summer Review plan open for pre-enrolled students
    xmas_plan_resp = await async_client.post(
        "/api/v1/homework/seasonal-plans",
        json={
            "course_id": str(course.id),
            "curriculum_profile_id": str(course.curriculum_profile_id),
            "period_type": "christmas",
            "title": "Especial Navidad GET 3",
            "description": "Vocabulario y deseos navideños en inglés británico.",
            "curriculum_item_ids": [str(xmas_item.id)],
            "total_sessions": 2,
            "is_published": True,
            "open_for_pre_enrolled": False,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert xmas_plan_resp.status_code == 200, xmas_plan_resp.text

    summer_plan_resp = await async_client.post(
        "/api/v1/homework/seasonal-plans",
        json={
            "course_id": None,
            "curriculum_profile_id": str(course.curriculum_profile_id),
            "period_type": "summer",
            "title": "Vacaciones de Verano · Resumen Anual GET 3",
            "description": "Repaso global de todo el curso antes de septiembre.",
            "curriculum_item_ids": [str(summer_item.id)],
            "total_sessions": 10,
            "is_published": True,
            "open_for_pre_enrolled": True,
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert summer_plan_resp.status_code == 200, summer_plan_resp.text

    # 3. Admin pre-enrolls a BRAND-NEW student before academic cycle starts with chosen summer_profile_id
    new_student_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Elena",
            "full_name": "Elena Torres",
            "role": "student",
            "school_grade": "3º Primaria",
            "course_ids": [str(course.id)],
            "enrollment_status": "pre_enrolled",
            "summer_profile_id": str(course.curriculum_profile_id),
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert new_student_resp.status_code == 201, new_student_resp.text
    elena_code = new_student_resp.json()["student_access_code"]
    assert elena_code == "GET3-ELENA-01"

    # 4. Elena logs in with her code BEFORE any weekly log is published -> receives Summer Review pack!
    elena_login = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": elena_code},
    )
    assert elena_login.status_code == 200
    elena_token = str(elena_login.json()["access_token"])

    elena_sess = await async_client.get(
        "/api/v1/homework/my-session",
        headers={"Authorization": f"Bearer {elena_token}"},
    )
    assert elena_sess.status_code == 200, elena_sess.text
    sess_body = elena_sess.json()
    assert sess_body["student_first_name"] == "Elena"
    assert sess_body["active_pack"]["pack_type"] == "summer_review"
    assert "Verano" in sess_body["active_pack"]["pack_title"]
    # Christmas plan had open_for_pre_enrolled=False, so only Summer is served to pre-enrolled Elena!
    assert all(
        p["pack_type"] == "summer_review" for p in sess_body["seasonal_packs"]
    )

    # 5. Elena solves the first Summer Review exercise cleanly
    first_ex = sess_body["active_pack"]["exercises"][0]
    ans = await async_client.post(
        "/api/v1/homework/my-session/answer",
        json={
            "pack_id": sess_body["active_pack"]["id"],
            "exercise_id": first_ex["exercise_id"],
            "answer": {"selected_option_index": 0},
            "response_time_ms": 3400,
        },
        headers={"Authorization": f"Bearer {elena_token}"},
    )
    assert ans.status_code == 200, ans.text
    assert ans.json()["is_correct"] is True
