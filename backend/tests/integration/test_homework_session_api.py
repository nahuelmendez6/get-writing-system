"""Integration tests for HW-BE-03 student session endpoints, fallback, and publish."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.homework import pack_service
from app.homework import tasks as homework_tasks
from app.homework.ai_client import HomeworkAIServiceError
from app.homework.exercise_schemas import HomeworkGenerationRequest, HomeworkPackOutput
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkPack,
    HomeworkPackStatus,
    UnitType,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import HomeworkPackGenerationService, hash_access_token
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)

FORBIDDEN_RESPONSE_KEYS: frozenset[str] = frozenset(
    {
        "correct_option_index",
        "accepted_answers",
        "accepted_sentences",
        "correct_bucket",
        "learning_band",
        "band_snapshot",
        "difficulty_band",
        "hint",
        "positive_feedback",
    }
)


def _collect_keys(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        for k, v in node.items():
            found.add(str(k))
            found.update(_collect_keys(v))
    elif isinstance(node, list):
        for item in node:
            found.update(_collect_keys(item))
    return found


def _build_full_7_archetype_pack(
    *,
    band: str,
    pack_type: str = "daily",
    prompt_prefix: str = "Day 1",
) -> HomeworkPackOutput:
    return HomeworkPackOutput.model_validate(
        {
            "pack_title": f"GET 3 {pack_type} — {prompt_prefix}",
            "estimated_minutes": 8,
            "model_used": "gemini-3.5-flash",
            "prompt_version": "hw_gen_v1.0",
            "token_usage": {
                "input_tokens": 900,
                "output_tokens": 550,
                "total_tokens": 1450,
                "estimated_cost_eur": 0.0008,
                "estimated_cost_usd": 0.0009,
            },
            "exercises": [
                {
                    "exercise_id": "ex-1",
                    "archetype": "multiple_choice",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Choose the right option.",
                    "hint": "Secret hint 1",
                    "positive_feedback": "Well done!",
                    "options": ["some", "any", "a"],
                    "correct_option_index": 1,
                },
                {
                    "exercise_id": "ex-2",
                    "archetype": "dialogue_response",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Reply politely.",
                    "hint": "Secret hint 2",
                    "positive_feedback": "Lovely!",
                    "speaker_name": "Shopkeeper",
                    "speaker_line": "Can I help you?",
                    "options": ["Can I have some apples, please?", "I am blue."],
                    "correct_option_index": 0,
                },
                {
                    "exercise_id": "ex-3",
                    "archetype": "fill_blank_bank",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Fill the blank.",
                    "hint": "Secret hint 3",
                    "positive_feedback": "Brilliant!",
                    "sentence_template": "There isn't ___ milk left.",
                    "word_bank": ["any", "some"],
                    "accepted_answers": ["any"],
                    "allow_free_typing": False,
                },
                {
                    "exercise_id": "ex-4",
                    "archetype": "word_unscramble",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Order the words.",
                    "hint": "Secret hint 4",
                    "positive_feedback": "Great job!",
                    "scrambled_tokens": ["water?", "some", "I", "have", "Can"],
                    "accepted_sentences": ["Can I have some water?"],
                },
                {
                    "exercise_id": "ex-5",
                    "archetype": "bucket_sort",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Sort into Some or Any.",
                    "hint": "Secret hint 5",
                    "positive_feedback": "Awesome!",
                    "bucket_a_label": "Positive (some)",
                    "bucket_b_label": "Negative / Question (any)",
                    "items": [
                        {"text": "We have got ___ grapes.", "correct_bucket": "A"},
                        {"text": "Have we got ___ juice?", "correct_bucket": "B"},
                        {"text": "There isn't ___ bread.", "correct_bucket": "B"},
                    ],
                },
                {
                    "exercise_id": "ex-6",
                    "archetype": "short_text_cloze",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Complete the picnic note.",
                    "hint": "Secret hint 6",
                    "positive_feedback": "Super reader!",
                    "text": "Sam bought [1] bread and saw [2] at the market.",
                    "gaps": [
                        {
                            "gap_number": 1,
                            "options": ["some", "any"],
                            "accepted_answers": ["some"],
                            "max_words": 1,
                        },
                        {
                            "gap_number": 2,
                            "options": None,
                            "accepted_answers": ["his friend"],
                            "max_words": 3,
                        },
                    ],
                },
                {
                    "exercise_id": "ex-7",
                    "archetype": "phonics_sound_match",
                    "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                    "difficulty_band": band,
                    "prompt": f"{prompt_prefix}: Match the phoneme.",
                    "hint": "Secret hint 7",
                    "positive_feedback": "Spot on!",
                    "target_phoneme": "/ʃ/",
                    "audio_asset_key": "phonics/sh.mp3",
                    "options": ["shop", "cat"],
                    "correct_option_index": 0,
                },
            ],
        }
    )


async def _seed_session_fixture(
    db_session: AsyncSession,
) -> dict[str, Any]:
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3 — Team Up Now 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
        session_minutes_target=10,
        exercises_per_daily_pack=7,
        exercises_per_friday_quiz=10,
        allowed_archetypes=[
            "multiple_choice",
            "dialogue_response",
            "fill_blank_bank",
            "word_unscramble",
            "bucket_sort",
            "short_text_cloze",
            "phonics_sound_match",
        ],
    )
    db_session.add(profile)
    await db_session.flush()

    unit = CurriculumUnit(
        profile_id=profile.id,
        code="GET3-U2",
        title="Unit 2: Shop Talk",
        unit_type=UnitType.BOOK,
        term=1,
        sort_order=1,
    )
    db_session.add(unit)
    await db_session.flush()

    item = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U2-GRAM-SOME-ANY",
        title="Some and Any",
        item_type=CurriculumItemType.GRAMMAR,
        target_content={"rules": ["some", "any"]},
        sort_order=1,
    )
    db_session.add(item)
    await db_session.flush()

    teacher = User(
        email="teacher.session@getidiomas.test",
        first_name="Claire",
        full_name="Claire Teacher",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    student = User(
        email="lucas.secret@getidiomas.test",
        first_name="Lucas",
        full_name="Lucas FernandezSecret",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    student_no_hw = User(
        email="nora@getidiomas.test",
        first_name="Nora",
        full_name="Nora Empty",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    db_session.add_all([teacher, student, student_no_hw])
    await db_session.flush()

    course = Course(
        code="GET3-TUE",
        name="GET 3 Tuesday 17:40",
        level="GET_3",
        curriculum_profile_id=profile.id,
    )
    db_session.add(course)
    await db_session.flush()

    db_session.add(CourseTeacher(course_id=course.id, teacher_id=teacher.id))
    db_session.add(
        CourseEnrollment(
            course_id=course.id,
            student_id=student.id,
            status=EnrollmentStatus.ACTIVE,
            learning_band=LearningBand.SUPPORT,
        )
    )
    await db_session.flush()

    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 10, 5),
        teacher_notes="Practice polite requests",
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log)
    await db_session.flush()
    db_session.add(WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item.id))
    await db_session.commit()

    return {
        "teacher": teacher,
        "student": student,
        "student_no_hw": student_no_hw,
        "course": course,
        "log": log,
        "item": item,
    }


@pytest.mark.asyncio
async def test_publish_dispatches_celery_task_and_handles_broker_outage(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /weekly-logs/{id}/publish wires Celery .delay() without blocking API."""
    env = await _seed_session_fixture(db_session)
    teacher: User = env["teacher"]
    course: Course = env["course"]
    item: CurriculumItem = env["item"]

    teacher_headers = {
        "Authorization": (
            f"Bearer {create_access_token(user_id=teacher.id, role=teacher.role)}"
        )
    }

    # Create a new draft log for week 2
    create_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=teacher_headers,
        json={
            "course_id": str(course.id),
            "week_start_date": "2026-10-12",
            "curriculum_item_ids": [str(item.id)],
        },
    )
    assert create_resp.status_code == 201
    draft_id = create_resp.json()["id"]

    dispatched: list[str] = []
    monkeypatch.setattr(
        homework_tasks.generate_initial_weekly_packs,
        "delay",
        lambda log_id_str: dispatched.append(log_id_str),
    )

    pub_resp = await async_client.post(
        f"/api/v1/homework/weekly-logs/{draft_id}/publish",
        headers=teacher_headers,
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["generation_hook_dispatched"] is True
    assert dispatched == [draft_id]

    # Broker outage on week 3 must still publish cleanly with dispatched=False
    create_resp_3 = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=teacher_headers,
        json={
            "course_id": str(course.id),
            "week_start_date": "2026-10-19",
            "curriculum_item_ids": [str(item.id)],
        },
    )
    draft_id_3 = create_resp_3.json()["id"]

    def _broker_down(_log_id: str) -> None:
        raise ConnectionError("Redis unavailable")

    monkeypatch.setattr(
        homework_tasks.generate_initial_weekly_packs,
        "delay",
        _broker_down,
    )
    pub_resp_3 = await async_client.post(
        f"/api/v1/homework/weekly-logs/{draft_id_3}/publish",
        headers=teacher_headers,
    )
    assert pub_resp_3.status_code == 200
    assert pub_resp_3.json()["status"] == "published"
    assert pub_resp_3.json()["generation_hook_dispatched"] is False


@pytest.mark.asyncio
async def test_session_by_token_returns_sanitized_pack_and_rejects_bad_tokens(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """GET /session/{token} returns zero solutions, zero learning_band, zero PII."""
    env = await _seed_session_fixture(db_session)
    student: User = env["student"]
    log: WeeklyClassLog = env["log"]

    class _StubAI:
        async def generate_pack(
            self, request: HomeworkGenerationRequest
        ) -> HomeworkPackOutput:
            return _build_full_7_archetype_pack(band=request.difficulty_band)

    batch = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=_StubAI(),
    )
    raw_token = batch.issued_tokens[str(student.id)]

    resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 1},
    )
    assert resp.status_code == 200
    data = resp.json()
    raw_text = resp.text

    # Student metadata & progress
    assert data["student_first_name"] == "Lucas"
    assert data["course_name"] == "GET 3 Tuesday 17:40"
    assert data["level_code"] == "GET_3"
    assert data["age_min"] == 8
    assert data["age_max"] == 10
    assert data["active_day_index"] == 1
    assert len(data["weekly_progress"]) == 5
    assert data["weekly_progress"][0]["status"] == "ready"
    assert data["weekly_progress"][1]["status"] == "not_generated"
    assert data["gamification"] == {
        "current_streak": 0,
        "longest_streak": 0,
        "total_stars": 0,
        "badges": [],
    }
    assert data["active_pack"] is not None
    assert len(data["active_pack"]["exercises"]) == 7

    # Security assertions: no answers, no learning_band, no PII surname/email
    all_keys = _collect_keys(data)
    assert not all_keys.intersection(FORBIDDEN_RESPONSE_KEYS)
    assert "FernandezSecret" not in raw_text
    assert "lucas.secret@getidiomas.test" not in raw_text
    assert "Secret hint" not in raw_text

    # Verify last_used_at was updated
    token_row = (
        await db_session.execute(
            select(WeeklyAccessToken).where(
                WeeklyAccessToken.token_hash == hash_access_token(raw_token)
            )
        )
    ).scalar_one()
    assert token_row.last_used_at is not None

    # Invalid token -> 401
    bad_resp = await async_client.get("/api/v1/homework/session/nonexistent-token-xyz")
    assert bad_resp.status_code == 401

    # Expired token -> 401
    token_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    await db_session.commit()
    exp_resp = await async_client.get(f"/api/v1/homework/session/{raw_token}")
    assert exp_resp.status_code == 401
    assert exp_resp.json()["detail"]["error_code"] == "HOMEWORK_TOKEN_EXPIRED"

    # Revoked token -> 401
    token_row.expires_at = datetime.now(UTC) + timedelta(days=5)
    token_row.revoked_at = datetime.now(UTC)
    await db_session.commit()
    rev_resp = await async_client.get(f"/api/v1/homework/session/{raw_token}")
    assert rev_resp.status_code == 401
    assert rev_resp.json()["detail"]["error_code"] == "HOMEWORK_TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_session_controlled_fallback_generates_day_and_degrades_gracefully(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing day triggers controlled fallback; AI outage returns pending safely."""
    env = await _seed_session_fixture(db_session)
    student: User = env["student"]
    log: WeeklyClassLog = env["log"]

    captured_requests: list[HomeworkGenerationRequest] = []

    class _FallbackStubAI:
        async def generate_pack(
            self, request: HomeworkGenerationRequest
        ) -> HomeworkPackOutput:
            captured_requests.append(request)
            return _build_full_7_archetype_pack(
                band=request.difficulty_band,
                pack_type=request.pack_type,
                prompt_prefix=f"Generated-{request.pack_type}",
            )

    # First generate Day 1 + token
    batch = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=_FallbackStubAI(),
    )
    raw_token = batch.issued_tokens[str(student.id)]
    assert len(captured_requests) == 1

    # Patch default HomeworkAIServiceClient used by fallback
    monkeypatch.setattr(
        pack_service,
        "HomeworkAIServiceClient",
        lambda: _FallbackStubAI(),
    )

    # Student opens Day 2 (not pregenerated) -> generated on demand with prior prompts
    day2_resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 2},
    )
    assert day2_resp.status_code == 200
    day2_data = day2_resp.json()
    assert day2_data["active_day_index"] == 2
    assert day2_data["active_pack"]["status"] == "ready"
    assert day2_data["active_pack"]["pack_type"] == "daily"
    assert len(captured_requests) == 2
    assert len(captured_requests[1].previous_prompts_to_avoid) == 7

    # Student opens Day 5 (Friday Mini-Quiz) -> pack_type=friday_quiz
    day5_resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 5},
    )
    assert day5_resp.status_code == 200
    assert day5_resp.json()["active_pack"]["pack_type"] == "friday_quiz"
    assert captured_requests[2].pack_type == "friday_quiz"

    # Simulate AI outage on Day 3 -> returns 200 with pending pack and enqueues Celery
    enqueued_fallback: list[tuple[Any, Any, int]] = []

    class _DownAI:
        async def generate_pack(
            self, request: HomeworkGenerationRequest
        ) -> HomeworkPackOutput:
            raise HomeworkAIServiceError("ai_service down", status_code=503)

    def _spy_dispatch_day_pack(
        *,
        weekly_log_id: Any,
        student_id: Any,
        day_index: int,
    ) -> bool:
        enqueued_fallback.append((weekly_log_id, student_id, day_index))
        return True

    monkeypatch.setattr(pack_service, "HomeworkAIServiceClient", lambda: _DownAI())
    monkeypatch.setattr(
        pack_service,
        "dispatch_student_day_pack_task",
        _spy_dispatch_day_pack,
    )

    day3_resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 3},
    )
    assert day3_resp.status_code == 200
    day3_data = day3_resp.json()
    assert day3_data["active_pack"]["status"] == "pending"
    assert day3_data["active_pack"]["exercises"] == []
    assert len(enqueued_fallback) == 1
    assert enqueued_fallback[0][2] == 3

    # Verify DB persisted placeholder pack in pending status
    day3_row = (
        await db_session.execute(
            select(HomeworkPack).where(
                HomeworkPack.weekly_log_id == log.id,
                HomeworkPack.student_id == student.id,
                HomeworkPack.day_index == 3,
            )
        )
    ).scalar_one()
    assert day3_row.status == HomeworkPackStatus.PENDING


@pytest.mark.asyncio
async def test_my_session_jwt_endpoint_rbac_and_sanitization(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """GET /my-session requires STUDENT JWT, returns sanitized pack, 404 if none."""
    env = await _seed_session_fixture(db_session)
    teacher: User = env["teacher"]
    student: User = env["student"]
    student_no_hw: User = env["student_no_hw"]
    log: WeeklyClassLog = env["log"]

    class _StubAI:
        async def generate_pack(
            self, request: HomeworkGenerationRequest
        ) -> HomeworkPackOutput:
            return _build_full_7_archetype_pack(band=request.difficulty_band)

    await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=_StubAI(),
    )

    # Unauthenticated -> 401
    assert (await async_client.get("/api/v1/homework/my-session")).status_code == 401

    # TEACHER -> 403
    teacher_headers = {
        "Authorization": (
            f"Bearer {create_access_token(user_id=teacher.id, role=teacher.role)}"
        )
    }
    assert (
        await async_client.get("/api/v1/homework/my-session", headers=teacher_headers)
    ).status_code == 403

    # STUDENT without published homework -> 404
    no_hw_token = create_access_token(
        user_id=student_no_hw.id,
        role=student_no_hw.role,
    )
    no_hw_headers = {"Authorization": f"Bearer {no_hw_token}"}
    assert (
        await async_client.get("/api/v1/homework/my-session", headers=no_hw_headers)
    ).status_code == 404

    # Active STUDENT -> 200 OK with sanitized session and zero answer/band leaks
    student_headers = {
        "Authorization": (
            f"Bearer {create_access_token(user_id=student.id, role=student.role)}"
        )
    }
    resp = await async_client.get(
        "/api/v1/homework/my-session",
        params={"day_index": 1},
        headers=student_headers,
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["student_first_name"] == "Lucas"
    assert payload["active_pack"]["status"] == "ready"
    assert len(payload["active_pack"]["exercises"]) == 7
    assert not _collect_keys(payload).intersection(FORBIDDEN_RESPONSE_KEYS)
