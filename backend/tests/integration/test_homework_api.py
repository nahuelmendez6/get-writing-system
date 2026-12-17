import uuid
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.homework import services as homework_services
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    UnitType,
)
from app.homework.schemas import CourseEnrollmentPublicSchema
from app.homework.seeds.loader import load_curriculum_seed, parse_seed_file
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)

GET3_SEED_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "homework"
    / "seeds"
    / "get3_curriculum.json"
)


@dataclass
class HomeworkTestFixtures:
    admin: User
    assigned_teacher: User
    unassigned_teacher: User
    inactive_teacher: User
    student_alice: User
    student_bruno: User
    profile_get3: CurriculumProfile
    profile_other: CurriculumProfile
    get3_items: list[CurriculumItem]
    other_item: CurriculumItem
    course: Course
    enrollment_alice: CourseEnrollment
    enrollment_bruno: CourseEnrollment

    def auth_headers(self, user: User) -> dict[str, str]:
        token = create_access_token(user_id=user.id, role=user.role)
        return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def hw_env(db_session: AsyncSession) -> HomeworkTestFixtures:
    """Seed GET 3 curriculum, a secondary profile, users, course, and enrollments."""
    seed = parse_seed_file(GET3_SEED_PATH)
    await load_curriculum_seed(db_session, seed)

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    profile_get3 = (
        await db_session.execute(
            select(CurriculumProfile)
            .where(CurriculumProfile.code == "GET_3")
            .options(
                selectinload(CurriculumProfile.units).selectinload(CurriculumUnit.items)
            )
        )
    ).scalar_one()

    ordered_units = sorted(profile_get3.units, key=lambda u: (u.term, u.sort_order))
    get3_items = [
        item
        for unit in ordered_units
        for item in sorted(unit.items, key=lambda i: i.sort_order)
    ]

    # Secondary profile for multi-profile listing and profile-mismatch validation
    profile_other = CurriculumProfile(
        code="GET_1",
        name="GET 1 (Starter)",
        age_min=6,
        age_max=7,
        cefr_level="Pre-A1",
        session_minutes_target=5,
        exercises_per_daily_pack=5,
        exercises_per_friday_quiz=6,
        allowed_archetypes=["multiple_choice", "phonics_sound_match"],
        band_defaults={"support": {}, "core": {}, "plus": {}},
        tone_guidelines="Playful and warm.",
    )
    other_unit = CurriculumUnit(
        profile=profile_other,
        code="GET1-U1",
        title="Colours and Numbers",
        unit_type=UnitType.BOOK,
        term=1,
        sort_order=1,
    )
    other_item = CurriculumItem(
        unit=other_unit,
        code="GET1-U1-VOC-01",
        title="Basic colours",
        item_type=CurriculumItemType.VOCABULARY,
        target_content={"words": ["red", "blue"]},
        common_traps=[],
        scaffolding_rules={},
        few_shot_examples=[],
        recycles_item_codes=[],
        sort_order=1,
    )

    admin = User(
        email="admin@getidiomas.test",
        first_name="Admin",
        full_name="Academy Admin",
        password_hash="$2b$12$hashedadmin",
        role=UserRole.ADMIN,
        is_active=True,
    )
    assigned_teacher = User(
        email="sophie@getidiomas.test",
        first_name="Sophie",
        full_name="Sophie Teacher",
        password_hash="$2b$12$hashedteacher",
        role=UserRole.TEACHER,
        is_active=True,
    )
    unassigned_teacher = User(
        email="other.teacher@getidiomas.test",
        first_name="Mark",
        full_name="Mark Other",
        password_hash="$2b$12$hashedother",
        role=UserRole.TEACHER,
        is_active=True,
    )
    inactive_teacher = User(
        email="inactive@getidiomas.test",
        first_name="Former",
        full_name="Former Teacher",
        password_hash="$2b$12$hashedinactive",
        role=UserRole.TEACHER,
        is_active=False,
    )
    student_alice = User(
        email="alice@getidiomas.test",
        first_name="Alice",
        full_name="Alice Garcia",
        password_hash="$2b$12$hashedalice",
        role=UserRole.STUDENT,
        is_active=True,
    )
    student_bruno = User(
        email="bruno@getidiomas.test",
        first_name="Bruno",
        full_name="Bruno Lopez",
        password_hash="$2b$12$hashedbruno",
        role=UserRole.STUDENT,
        is_active=True,
    )

    course = Course(
        code="GET3-MON-1740",
        name="GET 3 Monday 17:40",
        level="GET_3",
        academic_period="2026-2027",
        curriculum_profile_id=profile_get3.id,
    )

    db_session.add_all(
        [
            profile_other,
            other_unit,
            other_item,
            admin,
            assigned_teacher,
            unassigned_teacher,
            inactive_teacher,
            student_alice,
            student_bruno,
            course,
        ]
    )
    await db_session.flush()

    assignment = CourseTeacher(course_id=course.id, teacher_id=assigned_teacher.id)
    enrollment_alice = CourseEnrollment(
        course_id=course.id,
        student_id=student_alice.id,
        status=EnrollmentStatus.ACTIVE,
        learning_band=LearningBand.CORE,
    )
    enrollment_bruno = CourseEnrollment(
        course_id=course.id,
        student_id=student_bruno.id,
        status=EnrollmentStatus.ACTIVE,
        learning_band=LearningBand.PLUS,
    )
    db_session.add_all([assignment, enrollment_alice, enrollment_bruno])
    await db_session.commit()

    return HomeworkTestFixtures(
        admin=admin,
        assigned_teacher=assigned_teacher,
        unassigned_teacher=unassigned_teacher,
        inactive_teacher=inactive_teacher,
        student_alice=student_alice,
        student_bruno=student_bruno,
        profile_get3=profile_get3,
        profile_other=profile_other,
        get3_items=get3_items,
        other_item=other_item,
        course=course,
        enrollment_alice=enrollment_alice,
        enrollment_bruno=enrollment_bruno,
    )


@pytest.mark.asyncio
async def test_list_profiles_and_tree_with_covered_weeks(
    async_client: AsyncClient,
    hw_env: HomeworkTestFixtures,
) -> None:
    """Assigned teacher fetches profiles and ordered tree annotated with prior weeks."""
    headers = hw_env.auth_headers(hw_env.assigned_teacher)

    # 1. List profiles ordered by code
    resp_profiles = await async_client.get(
        "/api/v1/homework/curriculum/profiles", headers=headers
    )
    assert resp_profiles.status_code == 200
    profiles = resp_profiles.json()
    assert [p["code"] for p in profiles] == ["GET_1", "GET_3"]
    assert "units" not in profiles[0]

    # 2. Create two weekly logs covering item 0 (both weeks) and item 1 (week 1 only)
    item0 = hw_env.get3_items[0]
    item1 = hw_env.get3_items[1]

    log1_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-09-14",
            "curriculum_item_ids": [str(item0.id), str(item1.id)],
            "teacher_notes": "Week 1 focus",
        },
    )
    assert log1_resp.status_code == 201
    log1_id = log1_resp.json()["id"]

    publish_resp = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log1_id}/publish",
        headers=headers,
    )
    assert publish_resp.status_code == 200

    log2_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-09-21",
            "curriculum_item_ids": [str(item0.id)],
        },
    )
    assert log2_resp.status_code == 201
    log2_id = log2_resp.json()["id"]

    # 3. Tree without course_id has empty covered_weeks and strict ordering
    tree_plain = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{hw_env.profile_get3.id}/tree",
        headers=headers,
    )
    assert tree_plain.status_code == 200
    plain_data = tree_plain.json()
    assert plain_data["code"] == "GET_3"
    assert len(plain_data["units"]) == 15
    unit_keys = [(u["term"], u["sort_order"]) for u in plain_data["units"]]
    assert unit_keys == sorted(unit_keys)
    first_item_plain = plain_data["units"][0]["items"][0]
    assert first_item_plain["covered_weeks"] == []

    # 4. Tree with course_id annotates prior weeks chronologically
    tree_annotated = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{hw_env.profile_get3.id}/tree",
        params={"course_id": str(hw_env.course.id)},
        headers=headers,
    )
    assert tree_annotated.status_code == 200
    annotated_items = {
        item["id"]: item
        for unit in tree_annotated.json()["units"]
        for item in unit["items"]
    }
    assert annotated_items[str(item0.id)]["covered_weeks"] == [
        {
            "weekly_log_id": log1_id,
            "week_start_date": "2026-09-14",
            "status": "published",
        },
        {
            "weekly_log_id": log2_id,
            "week_start_date": "2026-09-21",
            "status": "draft",
        },
    ]
    assert annotated_items[str(item1.id)]["covered_weeks"] == [
        {
            "weekly_log_id": log1_id,
            "week_start_date": "2026-09-14",
            "status": "published",
        }
    ]


@pytest.mark.asyncio
async def test_private_roster_and_learning_band_updates(
    async_client: AsyncClient,
    db_session: AsyncSession,
    hw_env: HomeworkTestFixtures,
) -> None:
    """Teacher/Admin manage private learning bands; public schema never leaks band."""
    teacher_headers = hw_env.auth_headers(hw_env.assigned_teacher)
    admin_headers = hw_env.auth_headers(hw_env.admin)

    # Roster ordered by full_name and omits email/password_hash/birth_date
    roster_resp = await async_client.get(
        f"/api/v1/homework/courses/{hw_env.course.id}/roster",
        headers=teacher_headers,
    )
    assert roster_resp.status_code == 200
    roster = roster_resp.json()
    assert roster["course_id"] == str(hw_env.course.id)
    assert [s["full_name"] for s in roster["students"]] == [
        "Alice Garcia",
        "Bruno Lopez",
    ]
    assert roster["students"][0]["learning_band"] == "core"
    assert roster["students"][1]["learning_band"] == "plus"
    for entry in roster["students"]:
        assert "email" not in entry
        assert "password_hash" not in entry
        assert "birth_date" not in entry
        assert "guardian_consent_json" not in entry

    # Assigned teacher updates Alice's band to support
    patch_resp = await async_client.patch(
        f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{hw_env.student_alice.id}/band",
        headers=teacher_headers,
        json={"learning_band": "support"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["learning_band"] == "support"

    # Admin updates Alice's band to plus
    admin_patch = await async_client.patch(
        f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{hw_env.student_alice.id}/band",
        headers=admin_headers,
        json={"learning_band": "plus"},
    )
    assert admin_patch.status_code == 200
    assert admin_patch.json()["learning_band"] == "plus"

    # Verify CourseEnrollmentPublicSchema NEVER exposes learning_band
    await db_session.refresh(hw_env.enrollment_alice)
    assert hw_env.enrollment_alice.learning_band == LearningBand.PLUS
    public_serialized = CourseEnrollmentPublicSchema.model_validate(
        hw_env.enrollment_alice
    ).model_dump()
    assert "learning_band" not in public_serialized
    assert "learning_band" not in CourseEnrollmentPublicSchema.model_fields

    # Invalid band value -> 422
    invalid_band = await async_client.patch(
        f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{hw_env.student_alice.id}/band",
        headers=teacher_headers,
        json={"learning_band": "super_genius"},
    )
    assert invalid_band.status_code == 422


@pytest.mark.asyncio
async def test_weekly_log_full_lifecycle_and_publish_hook(
    async_client: AsyncClient,
    hw_env: HomeworkTestFixtures,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Create, list, read, update, and publish weekly log invoking Celery hook."""
    headers = hw_env.auth_headers(hw_env.assigned_teacher)
    item0 = hw_env.get3_items[0]
    item1 = hw_env.get3_items[1]
    item2 = hw_env.get3_items[2]

    hook_calls: list[dict[str, Any]] = []

    def _spy_hook(
        *, weekly_log_id: uuid.UUID, course_id: uuid.UUID, item_count: int
    ) -> bool:
        hook_calls.append(
            {
                "weekly_log_id": weekly_log_id,
                "course_id": course_id,
                "item_count": item_count,
            }
        )
        return True

    monkeypatch.setattr(homework_services, "on_weekly_log_published", _spy_hook)

    # Create draft with duplicate item IDs -> deduplicated
    create_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-10-05",
            "curriculum_item_ids": [str(item0.id), str(item0.id)],
            "teacher_notes": "Initial draft notes",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    log_id = created["id"]
    assert created["teacher_id"] == str(hw_env.assigned_teacher.id)
    assert created["status"] == "draft"
    assert created["published_at"] is None
    assert created["curriculum_item_ids"] == [str(item0.id)]

    # Create second week to test newest-first history ordering
    week2_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-10-12",
            "curriculum_item_ids": [],
        },
    )
    assert week2_resp.status_code == 201

    list_resp = await async_client.get(
        "/api/v1/homework/weekly-logs",
        params={"course_id": str(hw_env.course.id)},
        headers=headers,
    )
    assert list_resp.status_code == 200
    assert [entry["week_start_date"] for entry in list_resp.json()] == [
        "2026-10-12",
        "2026-10-05",
    ]

    # GET detail
    get_resp = await async_client.get(
        f"/api/v1/homework/weekly-logs/{log_id}", headers=headers
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["teacher_notes"] == "Initial draft notes"

    # PATCH draft items and clear notes explicitly with null
    patch_resp = await async_client.patch(
        f"/api/v1/homework/weekly-logs/{log_id}",
        headers=headers,
        json={
            "curriculum_item_ids": [str(item1.id), str(item2.id)],
            "teacher_notes": None,
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["curriculum_item_ids"] == [str(item1.id), str(item2.id)]
    assert patched["teacher_notes"] is None

    # Publish triggers hook and records UTC published_at
    pub_resp = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
    )
    assert pub_resp.status_code == 200
    pub_data = pub_resp.json()
    assert pub_data["status"] == "published"
    assert pub_data["published_at"] is not None
    assert pub_data["generation_hook_dispatched"] is True
    assert len(hook_calls) == 1
    assert hook_calls[0] == {
        "weekly_log_id": uuid.UUID(log_id),
        "course_id": hw_env.course.id,
        "item_count": 2,
    }

    # Controlled update on published log: notes allowed, non-empty items allowed
    pub_patch_ok = await async_client.patch(
        f"/api/v1/homework/weekly-logs/{log_id}",
        headers=headers,
        json={"teacher_notes": "Added after class review"},
    )
    assert pub_patch_ok.status_code == 200
    assert pub_patch_ok.json()["teacher_notes"] == "Added after class review"
    assert pub_patch_ok.json()["curriculum_item_ids"] == [str(item1.id), str(item2.id)]

    # Clearing items on a published log is rejected with 409 Conflict
    pub_patch_empty = await async_client.patch(
        f"/api/v1/homework/weekly-logs/{log_id}",
        headers=headers,
        json={"curriculum_item_ids": []},
    )
    assert pub_patch_empty.status_code == 409
    assert (
        pub_patch_empty.json()["detail"]["error_code"] == "PUBLISHED_LOG_REQUIRES_ITEMS"
    )


@pytest.mark.asyncio
async def test_error_codes_404_409_and_profile_mismatch(
    async_client: AsyncClient,
    hw_env: HomeworkTestFixtures,
) -> None:
    """Validate 404, 409 (duplicate week, empty publish, double publish), and 400."""
    headers = hw_env.auth_headers(hw_env.assigned_teacher)
    unknown_id = uuid.uuid4()

    # 404 on unknown profile, course, enrollment, log, and curriculum item
    assert (
        await async_client.get(
            f"/api/v1/homework/curriculum/profiles/{unknown_id}/tree", headers=headers
        )
    ).status_code == 404
    assert (
        await async_client.get(
            f"/api/v1/homework/courses/{unknown_id}/roster", headers=headers
        )
    ).status_code == 404
    assert (
        await async_client.patch(
            f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{unknown_id}/band",
            headers=headers,
            json={"learning_band": "support"},
        )
    ).status_code == 404
    assert (
        await async_client.get(
            f"/api/v1/homework/weekly-logs/{unknown_id}", headers=headers
        )
    ).status_code == 404
    assert (
        await async_client.post(
            "/api/v1/homework/weekly-logs",
            headers=headers,
            json={
                "course_id": str(hw_env.course.id),
                "week_start_date": "2026-11-02",
                "curriculum_item_ids": [str(unknown_id)],
            },
        )
    ).status_code == 404

    # 400 when selecting an item from a different curriculum profile (GET_1 vs GET_3)
    mismatch_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-11-02",
            "curriculum_item_ids": [str(hw_env.other_item.id)],
        },
    )
    assert mismatch_resp.status_code == 400
    assert mismatch_resp.json()["detail"]["error_code"] == "CURRICULUM_PROFILE_MISMATCH"

    # Create empty draft -> publish returns 409 (WEEKLY_LOG_EMPTY_ITEMS)
    empty_draft = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-11-02",
            "curriculum_item_ids": [],
        },
    )
    assert empty_draft.status_code == 201
    draft_id = empty_draft.json()["id"]

    empty_pub = await async_client.post(
        f"/api/v1/homework/weekly-logs/{draft_id}/publish",
        headers=headers,
    )
    assert empty_pub.status_code == 409
    assert empty_pub.json()["detail"]["error_code"] == "WEEKLY_LOG_EMPTY_ITEMS"

    # Duplicate week_start_date for same course -> 409 (WEEKLY_LOG_ALREADY_EXISTS)
    dup_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-11-02",
            "curriculum_item_ids": [str(hw_env.get3_items[0].id)],
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["detail"]["error_code"] == "WEEKLY_LOG_ALREADY_EXISTS"

    # Populate item, publish once -> 200, publish second time -> 409
    await async_client.patch(
        f"/api/v1/homework/weekly-logs/{draft_id}",
        headers=headers,
        json={"curriculum_item_ids": [str(hw_env.get3_items[0].id)]},
    )
    first_pub = await async_client.post(
        f"/api/v1/homework/weekly-logs/{draft_id}/publish",
        headers=headers,
    )
    assert first_pub.status_code == 200

    second_pub = await async_client.post(
        f"/api/v1/homework/weekly-logs/{draft_id}/publish",
        headers=headers,
    )
    assert second_pub.status_code == 409
    assert second_pub.json()["detail"]["error_code"] == "WEEKLY_LOG_ALREADY_PUBLISHED"


@pytest.mark.asyncio
async def test_rbac_matrix_401_and_403_across_all_endpoints(
    async_client: AsyncClient,
    hw_env: HomeworkTestFixtures,
) -> None:
    """Verify 401 unauth/expired/inactive, 403 STUDENT, and 403 unassigned TEACHER."""
    teacher_headers = hw_env.auth_headers(hw_env.assigned_teacher)
    student_headers = hw_env.auth_headers(hw_env.student_alice)
    unassigned_headers = hw_env.auth_headers(hw_env.unassigned_teacher)
    inactive_headers = hw_env.auth_headers(hw_env.inactive_teacher)
    expired_token = create_access_token(
        user_id=hw_env.assigned_teacher.id,
        role=UserRole.TEACHER,
        expires_delta=timedelta(minutes=-1),
    )
    expired_headers = {"Authorization": f"Bearer {expired_token}"}

    # Seed one draft log to exercise GET/PATCH/publish log endpoints
    seed_log = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=teacher_headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-11-09",
            "curriculum_item_ids": [str(hw_env.get3_items[0].id)],
        },
    )
    assert seed_log.status_code == 201
    log_id = seed_log.json()["id"]

    all_endpoints: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/v1/homework/curriculum/profiles", None),
        (
            "GET",
            f"/api/v1/homework/curriculum/profiles/{hw_env.profile_get3.id}/tree",
            None,
        ),
        (
            "GET",
            f"/api/v1/homework/courses/{hw_env.course.id}/roster",
            None,
        ),
        (
            "PATCH",
            f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{hw_env.student_alice.id}/band",
            {"learning_band": "support"},
        ),
        (
            "POST",
            "/api/v1/homework/weekly-logs",
            {
                "course_id": str(hw_env.course.id),
                "week_start_date": "2026-11-16",
                "curriculum_item_ids": [str(hw_env.get3_items[0].id)],
            },
        ),
        (
            "GET",
            f"/api/v1/homework/weekly-logs?course_id={hw_env.course.id}",
            None,
        ),
        ("GET", f"/api/v1/homework/weekly-logs/{log_id}", None),
        (
            "PATCH",
            f"/api/v1/homework/weekly-logs/{log_id}",
            {"teacher_notes": "unauthorized edit"},
        ),
        ("POST", f"/api/v1/homework/weekly-logs/{log_id}/publish", None),
    ]

    for method, url, body in all_endpoints:
        # 1. Missing token -> 401 with WWW-Authenticate: Bearer
        r_unauth = await async_client.request(method, url, json=body)
        assert r_unauth.status_code == 401, f"Expected 401 on {method} {url}"
        assert r_unauth.headers.get("www-authenticate") == "Bearer"

        # 2. Expired token -> 401
        r_exp = await async_client.request(
            method, url, json=body, headers=expired_headers
        )
        assert r_exp.status_code == 401, f"Expected 401 expired on {method} {url}"

        # 3. Inactive teacher -> 401
        r_inactive = await async_client.request(
            method, url, json=body, headers=inactive_headers
        )
        assert r_inactive.status_code == 401, f"Expected 401 inactive on {method} {url}"

        # 4. STUDENT -> 403 Forbidden everywhere and zero learning_band leakage
        r_student = await async_client.request(
            method, url, json=body, headers=student_headers
        )
        assert r_student.status_code == 403, f"Expected 403 STUDENT on {method} {url}"
        assert "learning_band" not in r_student.text

    # 5. Unassigned TEACHER -> 403 on all course/log-scoped endpoints
    course_scoped_endpoints: list[tuple[str, str, dict[str, Any] | None]] = [
        (
            "GET",
            f"/api/v1/homework/curriculum/profiles/{hw_env.profile_get3.id}/tree?course_id={hw_env.course.id}",
            None,
        ),
        ("GET", f"/api/v1/homework/courses/{hw_env.course.id}/roster", None),
        (
            "PATCH",
            f"/api/v1/homework/courses/{hw_env.course.id}/enrollments/{hw_env.student_alice.id}/band",
            {"learning_band": "support"},
        ),
        (
            "POST",
            "/api/v1/homework/weekly-logs",
            {
                "course_id": str(hw_env.course.id),
                "week_start_date": "2026-11-23",
                "curriculum_item_ids": [str(hw_env.get3_items[0].id)],
            },
        ),
        ("GET", f"/api/v1/homework/weekly-logs?course_id={hw_env.course.id}", None),
        ("GET", f"/api/v1/homework/weekly-logs/{log_id}", None),
        (
            "PATCH",
            f"/api/v1/homework/weekly-logs/{log_id}",
            {"teacher_notes": "unassigned edit"},
        ),
        ("POST", f"/api/v1/homework/weekly-logs/{log_id}/publish", None),
    ]
    for method, url, body in course_scoped_endpoints:
        r_unassigned = await async_client.request(
            method, url, json=body, headers=unassigned_headers
        )
        assert r_unassigned.status_code == 403, (
            f"Expected 403 unassigned TEACHER on {method} {url}"
        )
        assert "learning_band" not in r_unassigned.text

    # 6. ADMIN can access course-scoped endpoints without being in course_teachers
    admin_headers = hw_env.auth_headers(hw_env.admin)
    r_admin_roster = await async_client.get(
        f"/api/v1/homework/courses/{hw_env.course.id}/roster",
        headers=admin_headers,
    )
    assert r_admin_roster.status_code == 200
    r_admin_logs = await async_client.get(
        f"/api/v1/homework/weekly-logs?course_id={hw_env.course.id}",
        headers=admin_headers,
    )
    assert r_admin_logs.status_code == 200


@pytest.mark.asyncio
async def test_openapi_exposes_all_hw_be_02_endpoints(
    async_client: AsyncClient,
) -> None:
    """Verify all 9 HW-BE-02 endpoints appear in OpenAPI without breaking Writing."""
    resp = await async_client.get("/api/v1/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]

    expected_paths = [
        "/api/v1/homework/health",
        "/api/v1/homework/curriculum/profiles",
        "/api/v1/homework/curriculum/profiles/{profile_id}/tree",
        "/api/v1/homework/courses/{course_id}/roster",
        "/api/v1/homework/courses/{course_id}/enrollments/{student_id}/band",
        "/api/v1/homework/weekly-logs",
        "/api/v1/homework/weekly-logs/{log_id}",
        "/api/v1/homework/weekly-logs/{log_id}/publish",
        "/api/v1/rubrics",
        "/api/v1/consumption/summary",
    ]
    for path in expected_paths:
        assert path in paths, f"Missing OpenAPI path: {path}"


@pytest.mark.asyncio
async def test_flexible_day_by_day_marking_and_progressive_publishing(
    async_client: AsyncClient,
    hw_env: HomeworkTestFixtures,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify teachers can mark & publish topics day-by-day while keeping full-week mode."""
    day_hook_calls: list[dict[str, object]] = []

    def fake_days_hook(
        *,
        weekly_log_id: uuid.UUID,
        course_id: uuid.UUID,
        day_indices: list[int],
        item_count: int,
    ) -> bool:
        day_hook_calls.append(
            {
                "weekly_log_id": weekly_log_id,
                "course_id": course_id,
                "day_indices": day_indices,
                "item_count": item_count,
            }
        )
        return True

    monkeypatch.setattr(
        "app.homework.services.on_weekly_log_days_published", fake_days_hook
    )

    headers = hw_env.auth_headers(hw_env.assigned_teacher)
    item1, item2, item3 = hw_env.get3_items[0], hw_env.get3_items[1], hw_env.get3_items[2]

    # 1. Create draft with day-specific topics for Monday (day 1) & daily note
    create_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=headers,
        json={
            "course_id": str(hw_env.course.id),
            "week_start_date": "2026-11-16",
            "week_item_ids": [],
            "day_items": {"1": [str(item1.id)]},
            "day_notes": {"1": "Repasar vocabulario de lunes"},
            "teacher_notes": "Enfoque semanal general",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    log_data = create_resp.json()
    log_id = log_data["id"]
    assert log_data["status"] == "draft"
    assert log_data["published_days"] == []
    assert log_data["is_full_week_published"] is False
    assert log_data["week_item_ids"] == []
    assert log_data["day_items"] == {"1": [str(item1.id)]}
    assert log_data["day_notes"] == {"1": "Repasar vocabulario de lunes"}
    assert log_data["curriculum_item_ids"] == [str(item1.id)]

    # 2. Publishing Tuesday (day 2) without items for day 2 or week-level fails cleanly
    empty_tue = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
        json={"day_indices": [2]},
    )
    assert empty_tue.status_code == 409
    assert empty_tue.json()["detail"]["error_code"] == "WEEKLY_LOG_DAY_EMPTY_ITEMS"

    # 3. Publish ONLY Monday (day 1)
    pub_mon = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
        json={"day_indices": [1]},
    )
    assert pub_mon.status_code == 200, pub_mon.text
    mon_data = pub_mon.json()
    assert mon_data["status"] == "published"
    assert mon_data["published_days"] == [1]
    assert mon_data["newly_published_days"] == [1]
    assert mon_data["is_full_week_published"] is False
    assert len(day_hook_calls) == 1
    assert day_hook_calls[0]["day_indices"] == [1]

    # 4. Publishing Monday again is rejected with WEEKLY_LOG_ALREADY_PUBLISHED
    pub_mon_dup = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
        json={"day_indices": [1]},
    )
    assert pub_mon_dup.status_code == 409
    assert pub_mon_dup.json()["detail"]["error_code"] == "WEEKLY_LOG_ALREADY_PUBLISHED"

    # 5. Later on Wednesday, teacher adds Wednesday topics (day 3) + publishes Wednesday
    patch_wed = await async_client.patch(
        f"/api/v1/homework/weekly-logs/{log_id}",
        headers=headers,
        json={
            "day_items": {
                "1": [str(item1.id)],
                "3": [str(item2.id), str(item3.id)],
            },
            "day_notes": {
                "1": "Repasar vocabulario de lunes",
                "3": "Reforzar estructuras de miércoles",
            },
        },
    )
    assert patch_wed.status_code == 200, patch_wed.text
    assert patch_wed.json()["day_items"] == {
        "1": [str(item1.id)],
        "3": [str(item2.id), str(item3.id)],
    }

    pub_wed = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
        json={"day_indices": [3]},
    )
    assert pub_wed.status_code == 200, pub_wed.text
    assert pub_wed.json()["published_days"] == [1, 3]
    assert pub_wed.json()["newly_published_days"] == [3]
    assert len(day_hook_calls) == 2
    assert day_hook_calls[1]["day_indices"] == [3]

    # 6. Publishing the rest of the week (no body -> full week) publishes [2, 4, 5]
    pub_rest = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
    )
    assert pub_rest.status_code == 200, pub_rest.text
    rest_data = pub_rest.json()
    assert rest_data["published_days"] == [1, 2, 3, 4, 5]
    assert rest_data["newly_published_days"] == [2, 4, 5]
    assert rest_data["is_full_week_published"] is True
    assert day_hook_calls[2]["day_indices"] == [2, 4, 5]

    # 7. Calling full-week publish again now returns 409 WEEKLY_LOG_ALREADY_PUBLISHED
    pub_again = await async_client.post(
        f"/api/v1/homework/weekly-logs/{log_id}/publish",
        headers=headers,
    )
    assert pub_again.status_code == 409
    assert pub_again.json()["detail"]["error_code"] == "WEEKLY_LOG_ALREADY_PUBLISHED"
