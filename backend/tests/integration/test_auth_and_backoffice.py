"""Integration tests for HW-DEMO-01: real JWT auth, backoffice & weekly-link."""

import uuid
from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token, hash_password, verify_password
from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import hash_access_token
from app.models.academic import Course, CourseEnrollment, LearningBand, User, UserRole


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, object]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    data: dict[str, object] = resp.json()
    return data


@pytest.mark.asyncio
async def test_scrypt_password_hashing_and_jwt_login_flow(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify scrypt hashing, real login, /me, change-password, and inactive guard."""
    report = await seed_demo_data(db_session)
    await db_session.commit()
    assert report.profile_code == "GET_3"
    assert report.users_created == 6
    assert report.course_created is True
    assert report.enrollments_created == 3

    # Idempotent re-run must not duplicate accounts or courses
    second = await seed_demo_data(db_session)
    await db_session.commit()
    assert second.users_created == 0
    assert second.course_created is False
    assert second.enrollments_created == 0

    # Verify stored password is scrypt hash (never plaintext DNI)
    admin_user = (
        await db_session.execute(
            select(User).where(User.email == "admin@getidiomas.com")
        )
    ).scalar_one()
    assert admin_user.password_hash.startswith("scrypt$")
    assert "10000001" not in admin_user.password_hash
    assert verify_password("10000001", admin_user.password_hash) is True
    assert verify_password("wrong", admin_user.password_hash) is False

    # Wrong password -> 401
    bad_resp = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@getidiomas.com", "password": "wrong-password"},
    )
    assert bad_resp.status_code == 401

    # Valid login -> JWT with zero PII claims
    login_data = await _login(async_client, "ADMIN@getidiomas.com", "10000001")
    token = str(login_data["access_token"])
    decoded = decode_access_token(token)
    assert decoded.sub == admin_user.id
    assert decoded.role == UserRole.ADMIN

    # GET /api/v1/auth/me
    me_resp = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    me_body = me_resp.json()
    assert me_body["email"] == "admin@getidiomas.com"
    assert me_body["role"] == "admin"
    assert "password_hash" not in me_body
    assert "dni" not in me_body

    # Change password
    wrong_cp = await async_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "nope", "new_password": "NewPassword123"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert wrong_cp.status_code == 400

    ok_cp = await async_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "10000001", "new_password": "NewPassword123"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok_cp.status_code == 200

    # Old DNI no longer works; new password works
    old_resp = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@getidiomas.com", "password": "10000001"},
    )
    assert old_resp.status_code == 401
    await _login(async_client, "admin@getidiomas.com", "NewPassword123")


@pytest.mark.asyncio
async def test_users_backoffice_rbac_dni_onboarding_and_self_protection(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """ADMIN creates users with DNI hashed as initial password; non-ADMIN gets 403."""
    await seed_demo_data(db_session)
    await db_session.commit()

    admin_token = str(
        (await _login(async_client, "admin@getidiomas.com", "10000001"))["access_token"]
    )
    teacher_token = str(
        (await _login(async_client, "laura@getidiomas.com", "20000002"))["access_token"]
    )
    student_token = str(
        (await _login(async_client, "lucas@getidiomas.com", "30000001"))["access_token"]
    )

    # RBAC: TEACHER and STUDENT strictly get 403 on /api/v1/users
    for tok in (teacher_token, student_token):
        resp = await async_client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert resp.status_code == 403

    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    # ADMIN creates a new STUDENT with DNI as initial password and enrolls in GET 3
    create_resp = await async_client.post(
        "/api/v1/users",
        json={
            "first_name": "Sofía",
            "full_name": "Sofía Navarro",
            "email": "sofia@getidiomas.com",
            "dni": "44556677A",
            "role": "student",
            "birth_date": "2017-05-15",
            "course_ids": [str(course.id)],
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    created_user = create_resp.json()
    assert created_user["email"] == "sofia@getidiomas.com"
    assert "dni" not in created_user
    assert "password_hash" not in created_user
    assert len(created_user["courses"]) == 1
    assert created_user["courses"][0]["code"] == DEMO_COURSE_CODE

    # Verify default learning_band is 'core' in DB
    enr = (
        await db_session.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course.id,
                CourseEnrollment.student_id == uuid.UUID(created_user["id"]),
            )
        )
    ).scalar_one()
    assert enr.learning_band == LearningBand.CORE

    # New student can immediately log in using their DNI
    sofia_login = await _login(async_client, "sofia@getidiomas.com", "44556677A")
    assert sofia_login["user"]["email"] == "sofia@getidiomas.com"  # type: ignore[index]

    # Search and role filter
    search_resp = await async_client.get(
        "/api/v1/users?q=Sofía&role=student",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert search_resp.status_code == 200
    assert len(search_resp.json()) == 1

    # PATCH user with password reset
    patch_resp = await async_client.patch(
        f"/api/v1/users/{created_user['id']}",
        json={"full_name": "Sofía Navarro Ruiz", "reset_password": "99887766Z"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Sofía Navarro Ruiz"
    await _login(async_client, "sofia@getidiomas.com", "99887766Z")

    # Self-deletion protection for active admin
    admin_me = (
        await async_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"}
        )
    ).json()
    self_del = await async_client.delete(
        f"/api/v1/users/{admin_me['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert self_del.status_code == 400

    # Deactivate Sofía -> cannot log in anymore
    del_resp = await async_client.delete(
        f"/api/v1/users/{created_user['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_resp.status_code == 200
    blocked = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "sofia@getidiomas.com", "password": "99887766Z"},
    )
    assert blocked.status_code == 401


@pytest.mark.asyncio
async def test_courses_backoffice_and_student_privacy_scoping(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify course creation, teacher assignment, enrollment, and role scoping."""
    await seed_demo_data(db_session)
    await db_session.commit()

    admin_token = str(
        (await _login(async_client, "admin@getidiomas.com", "10000001"))["access_token"]
    )
    teacher_token = str(
        (await _login(async_client, "laura@getidiomas.com", "20000002"))["access_token"]
    )
    student_token = str(
        (await _login(async_client, "lucas@getidiomas.com", "30000001"))["access_token"]
    )

    profile = (
        await db_session.execute(
            select(CurriculumProfile).where(CurriculumProfile.code == "GET_3")
        )
    ).scalar_one()

    # Create a second course via ADMIN
    new_course_resp = await async_client.post(
        "/api/v1/courses",
        json={
            "code": "GET3-WED-1800",
            "name": "GET 3 Wednesday 18:00",
            "level": "A1",
            "academic_period": "2026-2027",
            "curriculum_profile_id": str(profile.id),
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert new_course_resp.status_code == 201, new_course_resp.text
    new_course_id = new_course_resp.json()["id"]

    # ADMIN sees 2 courses; TEACHER sees only 1 assigned course
    admin_courses = (
        await async_client.get(
            "/api/v1/courses", headers={"Authorization": f"Bearer {admin_token}"}
        )
    ).json()
    assert len(admin_courses) == 2

    teacher_courses = (
        await async_client.get(
            "/api/v1/courses", headers={"Authorization": f"Bearer {teacher_token}"}
        )
    ).json()
    assert len(teacher_courses) == 1
    assert teacher_courses[0]["code"] == DEMO_COURSE_CODE

    # STUDENT sees enrolled course with zero peer PII and zero learning_band
    student_courses = (
        await async_client.get(
            "/api/v1/courses", headers={"Authorization": f"Bearer {student_token}"}
        )
    ).json()
    assert len(student_courses) == 1
    assert student_courses[0]["students"] == []
    assert "learning_band" not in str(student_courses)

    # Assign teacher and enroll student on the new course, then remove both
    teacher_user = (
        await db_session.execute(
            select(User).where(User.email == "laura@getidiomas.com")
        )
    ).scalar_one()
    student_user = (
        await db_session.execute(
            select(User).where(User.email == "lucas@getidiomas.com")
        )
    ).scalar_one()

    add_t = await async_client.post(
        f"/api/v1/courses/{new_course_id}/teachers",
        json={"teacher_id": str(teacher_user.id)},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert add_t.status_code == 201
    assert len(add_t.json()["teachers"]) == 1

    add_s = await async_client.post(
        f"/api/v1/courses/{new_course_id}/enrollments",
        json={"student_id": str(student_user.id)},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert add_s.status_code == 201
    assert add_s.json()["student_count"] == 1

    rem_s = await async_client.delete(
        f"/api/v1/courses/{new_course_id}/enrollments/{student_user.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rem_s.status_code == 200
    assert rem_s.json()["student_count"] == 0

    rem_t = await async_client.delete(
        f"/api/v1/courses/{new_course_id}/teachers/{teacher_user.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rem_t.status_code == 200
    assert len(rem_t.json()["teachers"]) == 0


@pytest.mark.asyncio
async def test_issue_and_rotate_real_weekly_link(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Teacher issues and rotates SHA-256 WeeklyAccessToken for an enrolled student."""
    await seed_demo_data(db_session)
    await db_session.commit()

    teacher_token = str(
        (await _login(async_client, "laura@getidiomas.com", "20000002"))["access_token"]
    )
    student_token = str(
        (await _login(async_client, "lucas@getidiomas.com", "30000001"))["access_token"]
    )

    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()
    teacher = (
        await db_session.execute(
            select(User).where(User.email == "laura@getidiomas.com")
        )
    ).scalar_one()
    lucas = (
        await db_session.execute(
            select(User).where(User.email == "lucas@getidiomas.com")
        )
    ).scalar_one()
    item = (await db_session.execute(select(CurriculumItem).limit(1))).scalar_one()

    # Create a published weekly log
    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 12, 7),
        status=WeeklyLogStatus.PUBLISHED,
    )
    db_session.add(log)
    await db_session.flush()
    db_session.add(WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item.id))
    await db_session.commit()

    # STUDENT cannot issue weekly links (403)
    forbidden = await async_client.post(
        f"/api/v1/homework/courses/{course.id}/students/{lucas.id}/weekly-link",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert forbidden.status_code == 403

    # Assigned TEACHER issues real weekly link
    link_resp = await async_client.post(
        f"/api/v1/homework/courses/{course.id}/students/{lucas.id}/weekly-link",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert link_resp.status_code == 200, link_resp.text
    body = link_resp.json()
    raw_token = body["token"]
    assert body["share_url"].endswith(f"/hw/{raw_token}")

    # Verify ONLY SHA-256 hash is stored in DB (never raw token)
    stored = (
        await db_session.execute(
            select(WeeklyAccessToken).where(
                WeeklyAccessToken.weekly_log_id == log.id,
                WeeklyAccessToken.student_id == lucas.id,
            )
        )
    ).scalar_one()
    assert stored.token_hash == hash_access_token(raw_token)
    assert stored.token_hash != raw_token

    # Rotating link replaces hash cleanly without duplicate constraint failure
    rotated_resp = await async_client.post(
        f"/api/v1/homework/courses/{course.id}/students/{lucas.id}/weekly-link",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert rotated_resp.status_code == 200
    rotated_token = rotated_resp.json()["token"]
    assert rotated_token != raw_token

    # Verify helper hash_password sanity for empty string
    with pytest.raises(ValueError):
        hash_password("")


@pytest.mark.asyncio
async def test_admin_disable_reactivate_and_filter_courses(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Admin can disable/reactivate and filter courses; others see active only."""
    await seed_demo_data(db_session)
    await db_session.commit()

    admin_token = str(
        (await _login(async_client, "admin@getidiomas.com", "10000001"))["access_token"]
    )
    teacher_token = str(
        (await _login(async_client, "laura@getidiomas.com", "20000002"))["access_token"]
    )
    student_token = str(
        (await _login(async_client, "lucas@getidiomas.com", "30000001"))["access_token"]
    )

    demo_course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    # Teacher cannot disable a course (403)
    forbidden = await async_client.patch(
        f"/api/v1/courses/{demo_course.id}",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={"is_active": False},
    )
    assert forbidden.status_code == 403

    # Admin disables the demo course
    disable_resp = await async_client.patch(
        f"/api/v1/courses/{demo_course.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert disable_resp.status_code == 200, disable_resp.text
    assert disable_resp.json()["is_active"] is False

    # Default GET /courses hides disabled course for ADMIN, TEACHER, and STUDENT
    admin_default = await async_client.get(
        "/api/v1/courses",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_default.status_code == 200
    assert all(c["id"] != str(demo_course.id) for c in admin_default.json())

    teacher_list = await async_client.get(
        "/api/v1/courses?status=all",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert teacher_list.status_code == 200
    assert all(c["id"] != str(demo_course.id) for c in teacher_list.json())

    student_list = await async_client.get(
        "/api/v1/courses?status=inactive",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert student_list.status_code == 200
    assert all(c["id"] != str(demo_course.id) for c in student_list.json())

    # Admin CAN filter by status=inactive and status=all
    admin_inactive = await async_client.get(
        "/api/v1/courses?status=inactive",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_inactive.status_code == 200
    inactive_ids = [c["id"] for c in admin_inactive.json()]
    assert str(demo_course.id) in inactive_ids
    assert all(c["is_active"] is False for c in admin_inactive.json())

    admin_all = await async_client.get(
        "/api/v1/courses?status=all",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_all.status_code == 200
    assert any(c["id"] == str(demo_course.id) for c in admin_all.json())

    # Admin reactivates the course -> visible again by default
    reactivate_resp = await async_client.patch(
        f"/api/v1/courses/{demo_course.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": True},
    )
    assert reactivate_resp.status_code == 200
    assert reactivate_resp.json()["is_active"] is True

    admin_active_after = await async_client.get(
        "/api/v1/courses?status=active",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_active_after.status_code == 200
    assert any(c["id"] == str(demo_course.id) for c in admin_active_after.json())
