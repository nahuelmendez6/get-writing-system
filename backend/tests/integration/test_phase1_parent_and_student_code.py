"""Integration tests for Phase 1: Student code login, school_grade, parent role & portal."""

import uuid
from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.core.student_code import (
    build_parent_initial_password,
    student_login_rate_limiter,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    LearningBand,
    User,
)


async def _login_email(
    client: AsyncClient, email: str, password: str
) -> dict[str, object]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_student_code_login_optional_email_and_inline_parent_onboarding(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify student creation without email, auto-code, inline parent with auto password, and code login."""
    student_login_rate_limiter.reset()
    await seed_demo_data(db_session)
    await db_session.commit()

    admin_token = str(
        (await _login_email(async_client, "admin@getidiomas.com", "10000001"))[
            "access_token"
        ]
    )
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    # 1. Existing demo student logs in directly with simplified code (case-insensitive)
    code_resp = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": "  get3-lucas-01  "},
    )
    assert code_resp.status_code == 200, code_resp.text
    code_body = code_resp.json()
    assert code_body["user"]["role"] == "student"
    assert code_body["user"]["student_access_code"] == "GET3-LUCAS-01"
    assert code_body["user"]["school_grade"] == "Year 3 Primary"

    # 2. Admin creates a student WITHOUT email or DNI, with school_grade and inline parent checkbox
    create_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Mateo",
            "full_name": "Mateo García",
            "role": "student",
            "school_grade": "2º Primaria",
            "course_ids": [str(course.id)],
            "enrollment_status": "pre_enrolled",
            "summer_profile_id": str(course.curriculum_profile_id),
            "parent_assignment": {
                "create_parent": {
                    "first_name": "Carlos",
                    "full_name": "Carlos García",
                    "email": "carlos.garcia@familia.getidiomas.com",
                    "relationship_label": "Padre",
                }
            },
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    student_data = create_resp.json()
    assert student_data["email"] is None
    assert student_data["school_grade"] == "2º Primaria"
    assert student_data["student_access_code"] == "GET3-MATEO-01"
    assert student_data["generated_initial_password_hint"] == "mateogarcia"
    assert len(student_data["linked_parents"]) == 1
    assert (
        student_data["linked_parents"][0]["email"]
        == "carlos.garcia@familia.getidiomas.com"
    )
    assert student_data["courses"][0]["enrollment_status"] == "pre_enrolled"

    # Mateo logs in using his auto-generated student access code
    mateo_login = await async_client.post(
        "/api/v1/auth/student-login",
        json={"access_code": "GET3-MATEO-01"},
    )
    assert mateo_login.status_code == 200, mateo_login.text

    # Carlos (parent) logs in using auto-generated password 'mateogarcia'
    parent_login = await _login_email(
        async_client,
        "carlos.garcia@familia.getidiomas.com",
        build_parent_initial_password("Mateo García"),
    )
    assert parent_login["user"]["role"] == "parent"  # type: ignore[index]

    # Regenerate student code endpoint
    regen_resp = await async_client.post(
        f"/api/v1/users/{student_data['id']}/regenerate-student-code",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert regen_resp.status_code == 200
    assert regen_resp.json()["student_access_code"] == "GET3-MATEO-01"


@pytest.mark.asyncio
async def test_parent_portal_children_isolation_and_direct_homework_access(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Parents can list linked children, launch child homework directly, and never see other kids or learning_band."""
    student_login_rate_limiter.reset()
    await seed_demo_data(db_session)
    await db_session.commit()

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
    teacher = (
        await db_session.execute(
            select(User).where(User.email == "laura@getidiomas.com")
        )
    ).scalar_one()
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()
    item = (await db_session.execute(select(CurriculumItem).limit(1))).scalar_one()

    # Publish a weekly log & ready pack for Lucas
    week_start = date(2026, 12, 7)
    wlog = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=week_start,
        status=WeeklyLogStatus.PUBLISHED,
    )
    db_session.add(wlog)
    await db_session.flush()
    db_session.add(WeeklyLogItem(weekly_log_id=wlog.id, curriculum_item_id=item.id))

    pack = HomeworkPack(
        student_id=lucas.id,
        weekly_log_id=wlog.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=week_start,
        band_snapshot=LearningBand.CORE,
        pack_title="GET 3 — Practice Day 1",
        estimated_minutes=8,
        status=HomeworkPackStatus.READY,
        exercises_json=[
            {
                "exercise_id": "ex-1",
                "archetype": "multiple_choice",
                "curriculum_item_code": item.code,
                "difficulty_band": "core",
                "prompt": "I have P.E. ___ Wednesday.",
                "hint": "Recuerda la preposición para los días de la semana.",
                "positive_feedback": "Well done!",
                "audio_text": None,
                "options": ["on", "in", "at", "by"],
                "correct_option_index": 0,
            }
        ],
    )
    db_session.add(pack)
    await db_session.commit()

    # María (demo parent of Lucas) logs in with auto password 'lucasmartin'
    parent_login = await _login_email(
        async_client,
        "maria.martin@familia.getidiomas.com",
        "lucasmartin",
    )
    parent_token = str(parent_login["access_token"])
    headers = {"Authorization": f"Bearer {parent_token}"}

    # 1. List linked children — strictly zero learning_band
    children_resp = await async_client.get("/api/v1/parent/children", headers=headers)
    assert children_resp.status_code == 200, children_resp.text
    children = children_resp.json()
    assert len(children) == 1
    assert children[0]["student_id"] == str(lucas.id)
    assert children[0]["student_access_code"] == "GET3-LUCAS-01"
    assert children[0]["has_active_homework"] is True
    assert "learning_band" not in children[0]

    # 2. Launch Lucas's homework session directly from Parent Portal
    sess_resp = await async_client.get(
        f"/api/v1/homework/parent/children/{lucas.id}/session?day_index=1",
        headers=headers,
    )
    assert sess_resp.status_code == 200, sess_resp.text
    sess_data = sess_resp.json()
    assert sess_data["student_first_name"] == "Lucas"
    assert "learning_band" not in sess_data
    assert sess_data["active_pack"]["exercises"][0]["exercise_id"] == "ex-1"
    assert "correct_option_index" not in sess_data["active_pack"]["exercises"][0]

    # 3. Submit Lucas's answer directly from Parent Portal
    ans_resp = await async_client.post(
        f"/api/v1/homework/parent/children/{lucas.id}/answer",
        json={
            "pack_id": str(pack.id),
            "exercise_id": "ex-1",
            "answer": {"selected_option_index": 0},
            "response_time_ms": 3200,
        },
        headers=headers,
    )
    assert ans_resp.status_code == 200, ans_resp.text
    assert ans_resp.json()["is_correct"] is True
    assert ans_resp.json()["pack_completed"] is True

    # 4. Cross-family isolation: María CANNOT access Mia's session or summaries
    forbidden_sess = await async_client.get(
        f"/api/v1/homework/parent/children/{mia.id}/session",
        headers=headers,
    )
    assert forbidden_sess.status_code == 403

    forbidden_sum = await async_client.get(
        f"/api/v1/parent/children/{mia.id}/summaries",
        headers=headers,
    )
    assert forbidden_sum.status_code == 403

    # 5. Teacher can update enrollment summer_profile_id via PATCH /courses/{id}/enrollments/{student_id}
    teacher_token = str(
        (await _login_email(async_client, "laura@getidiomas.com", "20000002"))[
            "access_token"
        ]
    )
    profile = (
        await db_session.execute(select(CurriculumProfile).limit(1))
    ).scalar_one()
    patch_enr = await async_client.patch(
        f"/api/v1/courses/{course.id}/enrollments/{mia.id}",
        json={
            "status": "pre_enrolled",
            "summer_profile_id": str(profile.id),
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert patch_enr.status_code == 200, patch_enr.text
    enr_db = (
        await db_session.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course.id,
                CourseEnrollment.student_id == mia.id,
            )
        )
    ).scalar_one()
    assert enr_db.status == EnrollmentStatus.PRE_ENROLLED
    assert enr_db.summer_profile_id == profile.id
