"""Integration tests for HW-BE-04 answer submission & gamification endpoints."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.homework.gamification import (
    BADGE_FIRST_STEP,
    BADGE_FRIDAY_CHAMPION,
    BADGE_FULL_WEEK,
    BADGE_NEVER_GIVE_UP,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    StudentGamificationStats,
    UnitType,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import generate_raw_access_token, hash_access_token
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)


def _daily_pack_exercises() -> list[dict[str, Any]]:
    return [
        {
            "exercise_id": "ex-1",
            "archetype": "fill_blank_bank",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": "core",
            "prompt": "Complete the school rule.",
            "hint": "Not allowed = mustn't.",
            "positive_feedback": "Brilliant rule!",
            "sentence_template": "You ___ run in the hall.",
            "word_bank": ["mustn't", "don't have to"],
            "accepted_answers": ["mustn't"],
            "allow_free_typing": True,
        },
        {
            "exercise_id": "ex-2",
            "archetype": "bucket_sort",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": "core",
            "prompt": "Sort into Not Allowed or Not Necessary.",
            "hint": "Think if it is forbidden.",
            "positive_feedback": "Super sorting!",
            "bucket_a_label": "Not Allowed",
            "bucket_b_label": "Not Necessary",
            "items": [
                {"text": "Shout in the library", "correct_bucket": "A"},
                {"text": "Wear a coat indoors", "correct_bucket": "B"},
                {"text": "Eat during the exam", "correct_bucket": "A"},
            ],
        },
        {
            "exercise_id": "ex-3",
            "archetype": "short_text_cloze",
            "curriculum_item_code": "GET3-BM4-READ-STORY",
            "difficulty_band": "core",
            "prompt": "Complete the story gaps.",
            "hint": "Use 1 to 3 words in gap 2.",
            "positive_feedback": "Fantastic reading!",
            "text": "Anna [1] to the shop and bought [2].",
            "gaps": [
                {
                    "gap_number": 1,
                    "options": ["went", "go"],
                    "accepted_answers": ["went"],
                    "max_words": 1,
                },
                {
                    "gap_number": 2,
                    "options": None,
                    "accepted_answers": ["some fresh bread", "fresh bread"],
                    "max_words": 3,
                },
            ],
        },
    ]


def _friday_quiz_exercises() -> list[dict[str, Any]]:
    return [
        {
            "exercise_id": "fri-1",
            "archetype": "multiple_choice",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": "core",
            "prompt": "Choose the correct sentence.",
            "hint": "Should never appear on Friday quiz.",
            "positive_feedback": "Friday star!",
            "options": ["You mustn't run.", "You mustn't to run."],
            "correct_option_index": 0,
        },
        {
            "exercise_id": "fri-2",
            "archetype": "word_unscramble",
            "curriculum_item_code": "GET3-BM4-READ-STORY",
            "difficulty_band": "core",
            "prompt": "Build the sentence.",
            "hint": "Should never appear on Friday quiz.",
            "positive_feedback": "Spot on!",
            "scrambled_tokens": ["got", "I've", "apple.", "an"],
            "accepted_sentences": ["I've got an apple."],
        },
    ]


async def _seed_answer_env(db_session: AsyncSession) -> dict[str, Any]:
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3 — Team Up Now 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
        session_minutes_target=10,
        exercises_per_daily_pack=3,
        exercises_per_friday_quiz=2,
        allowed_archetypes=[
            "multiple_choice",
            "fill_blank_bank",
            "word_unscramble",
            "bucket_sort",
            "short_text_cloze",
        ],
    )
    db_session.add(profile)
    await db_session.flush()

    unit = CurriculumUnit(
        profile_id=profile.id,
        code="GET3-U4",
        title="Unit 4: Jobs & Duties",
        unit_type=UnitType.BOOK,
        term=1,
        sort_order=1,
    )
    db_session.add(unit)
    await db_session.flush()

    item_mustnt = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-GRAM-MUSTNT",
        title="Mustn't vs Don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        sort_order=1,
    )
    item_story = CurriculumItem(
        unit_id=unit.id,
        code="GET3-BM4-READ-STORY",
        title="Story Time Cloze",
        item_type=CurriculumItemType.READING_WRITING,
        sort_order=2,
    )
    db_session.add_all([item_mustnt, item_story])
    await db_session.flush()

    teacher = User(
        email="teacher.ans@getidiomas.test",
        first_name="Emma",
        full_name="Emma Teacher",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    student = User(
        email="sofia.ans@getidiomas.test",
        first_name="Sofia",
        full_name="Sofia Student",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    other_student = User(
        email="mateo.ans@getidiomas.test",
        first_name="Mateo",
        full_name="Mateo Other",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    db_session.add_all([teacher, student, other_student])
    await db_session.flush()

    course = Course(
        code="GET3-ANS",
        name="GET 3 Answer Test",
        level="GET_3",
        curriculum_profile_id=profile.id,
    )
    db_session.add(course)
    await db_session.flush()

    db_session.add_all(
        [
            CourseEnrollment(
                course_id=course.id,
                student_id=student.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.CORE,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=other_student.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.PLUS,
            ),
        ]
    )
    await db_session.flush()

    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 10, 5),
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log)
    await db_session.flush()
    db_session.add_all(
        [
            WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item_mustnt.id),
            WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item_story.id),
        ]
    )

    daily_pack = HomeworkPack(
        student_id=student.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.CORE,
        pack_title="GET 3 Daily Day 1",
        estimated_minutes=8,
        exercises_json=_daily_pack_exercises(),
        prompt_version="hw_gen_v1.0",
        model_used="gemini-3.5-flash",
        status=HomeworkPackStatus.READY,
    )
    friday_pack = HomeworkPack(
        student_id=student.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.FRIDAY_QUIZ,
        day_index=5,
        target_date=date(2026, 10, 9),
        band_snapshot=LearningBand.CORE,
        pack_title="GET 3 Friday Mini-Quiz",
        estimated_minutes=10,
        exercises_json=_friday_quiz_exercises(),
        prompt_version="hw_gen_v1.0",
        model_used="gemini-3.5-flash",
        status=HomeworkPackStatus.READY,
    )
    other_pack = HomeworkPack(
        student_id=other_student.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.PLUS,
        pack_title="Other Student Pack",
        estimated_minutes=8,
        exercises_json=_daily_pack_exercises(),
        status=HomeworkPackStatus.READY,
    )
    db_session.add_all([daily_pack, friday_pack, other_pack])

    raw_token = generate_raw_access_token()
    token_record = WeeklyAccessToken(
        student_id=student.id,
        weekly_log_id=log.id,
        token_hash=hash_access_token(raw_token),
        expires_at=datetime.now(UTC) + timedelta(days=10),
    )
    db_session.add(token_record)
    await db_session.commit()

    return {
        "teacher": teacher,
        "student": student,
        "other_student": other_student,
        "log": log,
        "daily_pack": daily_pack,
        "friday_pack": friday_pack,
        "other_pack": other_pack,
        "raw_token": raw_token,
        "item_mustnt": item_mustnt,
    }


@pytest.mark.asyncio
async def test_daily_pack_two_attempt_flow_pack_closure_and_session_sync(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Complete a 3-exercise daily pack via token endpoint and verify DB + session."""
    env = await _seed_answer_env(db_session)
    raw_token: str = env["raw_token"]
    daily_pack: HomeworkPack = env["daily_pack"]
    item_mustnt: CurriculumItem = env["item_mustnt"]

    # Ex 1 Attempt 1 (wrong): allow_retry=True, hint shown, NO correct_answer
    r1_fail = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-1",
            "answer": {"answer_text": "don't have to"},
            "response_time_ms": 2300,
        },
    )
    assert r1_fail.status_code == 200
    d1 = r1_fail.json()
    assert d1["is_correct"] is False
    assert d1["allow_retry"] is True
    assert d1["attempt_number"] == 1
    assert d1["hint"] == "Not allowed = mustn't."
    assert d1["correct_answer"] is None
    assert d1["pack_status"] == "in_progress"
    assert d1["stars_earned"] == 0
    assert "learning_band" not in r1_fail.text
    assert "band_snapshot" not in r1_fail.text

    # Ex 1 Attempt 2 (correct using expanded British form "must not"): Sin rendirse!
    r1_ok = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-1",
            "answer": {"answer_text": "must not"},
            "response_time_ms": 1800,
        },
    )
    assert r1_ok.status_code == 200
    d1_ok = r1_ok.json()
    assert d1_ok["is_correct"] is True
    assert d1_ok["allow_retry"] is False
    assert d1_ok["attempt_number"] == 2
    assert d1_ok["stars_earned"] == 2
    assert BADGE_NEVER_GIVE_UP in d1_ok["newly_unlocked_badges"]
    assert BADGE_FIRST_STEP in d1_ok["newly_unlocked_badges"]
    assert d1_ok["completed_exercises_count"] == 1

    # Re-submitting finalized Ex 1 -> 409 Conflict
    r1_dup = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-1",
            "answer": {"answer_text": "mustn't"},
        },
    )
    assert r1_dup.status_code == 409
    assert r1_dup.json()["detail"]["error_code"] == "EXERCISE_ALREADY_FINALIZED"

    # Ex 2 (bucket_sort) fails both attempts -> effort star + reveals solution
    wrong_buckets = {
        "Shout in the library": "B",
        "Wear a coat indoors": "B",
        "Eat during the exam": "A",
    }
    r2_a1 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-2",
            "answer": {"assignments": wrong_buckets},
        },
    )
    assert r2_a1.status_code == 200
    assert r2_a1.json()["allow_retry"] is True
    assert r2_a1.json()["correct_answer"] is None

    r2_a2 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-2",
            "answer": {"assignments": wrong_buckets},
        },
    )
    assert r2_a2.status_code == 200
    d2_a2 = r2_a2.json()
    assert d2_a2["allow_retry"] is False
    assert d2_a2["stars_earned"] == 1
    assert d2_a2["correct_answer"]["buckets"]["Shout in the library"] == "A"
    assert d2_a2["completed_exercises_count"] == 2

    # Ex 3 (short_text_cloze): >3 words fails attempt 1, valid closes the pack!
    r3_a1 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-3",
            "answer": {
                "gap_answers": {"1": "went", "2": "some very warm fresh bread"}
            },
        },
    )
    assert r3_a1.status_code == 200
    assert r3_a1.json()["gap_results"][1]["exceeded_max_words"] is True

    r3_a2 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-3",
            "answer": {"gap_answers": {"1": "went", "2": "some fresh bread"}},
            "response_time_ms": 4200,
        },
    )
    assert r3_a2.status_code == 200
    d3 = r3_a2.json()
    assert d3["is_correct"] is True
    assert d3["pack_completed"] is True
    assert d3["pack_status"] == "completed"
    assert d3["completed_exercises_count"] == 3
    # 2 exercise stars + 5 daily pack bonus = 7 stars on closing call
    assert d3["stars_earned"] == 7
    assert d3["gamification"]["total_stars"] == 10
    assert d3["gamification"]["current_streak"] == 1

    # Submitting again to completed pack -> 409 Conflict
    r_closed = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(daily_pack.id),
            "exercise_id": "ex-1",
            "answer": {"answer_text": "mustn't"},
        },
    )
    assert r_closed.status_code == 409
    assert r_closed.json()["detail"]["error_code"] == "PACK_ALREADY_COMPLETED"

    # Verify attempts persisted in DB with resolved curriculum_item_id
    attempts = (
        await db_session.execute(
            select(HomeworkAttempt).where(HomeworkAttempt.pack_id == daily_pack.id)
        )
    ).scalars().all()
    assert len(attempts) == 6
    assert attempts[0].curriculum_item_id == item_mustnt.id

    # Verify GET /session/{token} now returns live persisted gamification stats!
    session_resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 1},
    )
    assert session_resp.status_code == 200
    s_data = session_resp.json()
    assert s_data["gamification"]["total_stars"] == 10
    assert s_data["gamification"]["current_streak"] == 1
    assert BADGE_NEVER_GIVE_UP in s_data["gamification"]["badges"]
    assert s_data["weekly_progress"][0]["status"] == "completed"


@pytest.mark.asyncio
async def test_my_session_friday_quiz_full_week_badges_and_security(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """JWT /my-session/answer enforces RBAC, ownership, 1-attempt quiz & full week."""
    env = await _seed_answer_env(db_session)
    teacher: User = env["teacher"]
    student: User = env["student"]
    log: WeeklyClassLog = env["log"]
    daily_pack: HomeworkPack = env["daily_pack"]
    friday_pack: HomeworkPack = env["friday_pack"]
    other_pack: HomeworkPack = env["other_pack"]

    # Mark days 1..4 completed so finishing Friday unlocks Semana completa + Campeón
    daily_pack.status = HomeworkPackStatus.COMPLETED
    daily_pack.completed_at = datetime.now(UTC)
    for d_idx in (2, 3, 4):
        db_session.add(
            HomeworkPack(
                student_id=student.id,
                weekly_log_id=log.id,
                pack_type=HomeworkPackKind.DAILY,
                day_index=d_idx,
                target_date=date(2026, 10, 5) + timedelta(days=d_idx - 1),
                band_snapshot=LearningBand.CORE,
                pack_title=f"Day {d_idx}",
                estimated_minutes=8,
                exercises_json=[],
                status=HomeworkPackStatus.COMPLETED,
                completed_at=datetime.now(UTC),
            )
        )
    await db_session.commit()

    student_token = create_access_token(user_id=student.id, role=student.role)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    teacher_token = create_access_token(user_id=teacher.id, role=teacher.role)
    teacher_headers = {"Authorization": f"Bearer {teacher_token}"}

    # Unauthenticated -> 401
    assert (
        await async_client.post(
            "/api/v1/homework/my-session/answer",
            json={
                "pack_id": str(friday_pack.id),
                "exercise_id": "fri-1",
                "answer": {"selected_option_index": 0},
            },
        )
    ).status_code == 401

    # TEACHER -> 403
    assert (
        await async_client.post(
            "/api/v1/homework/my-session/answer",
            headers=teacher_headers,
            json={
                "pack_id": str(friday_pack.id),
                "exercise_id": "fri-1",
                "answer": {"selected_option_index": 0},
            },
        )
    ).status_code == 403

    # Submitting to another student's pack -> 404
    assert (
        await async_client.post(
            "/api/v1/homework/my-session/answer",
            headers=student_headers,
            json={
                "pack_id": str(other_pack.id),
                "exercise_id": "ex-1",
                "answer": {"answer_text": "mustn't"},
            },
        )
    ).status_code == 404

    # Friday Q1 fails -> 1 attempt only, NO hint, correct_answer revealed
    f1 = await async_client.post(
        "/api/v1/homework/my-session/answer",
        headers=student_headers,
        json={
            "pack_id": str(friday_pack.id),
            "exercise_id": "fri-1",
            "answer": {"selected_option_index": 1},
        },
    )
    assert f1.status_code == 200
    f1_data = f1.json()
    assert f1_data["is_correct"] is False
    assert f1_data["allow_retry"] is False
    assert f1_data["hint"] is None
    assert f1_data["correct_answer"]["correct_option_index"] == 0
    assert f1_data["stars_earned"] == 1

    # Friday Q2 succeeds ("I have got an apple" == "I've got an apple.") -> closes quiz!
    f2 = await async_client.post(
        "/api/v1/homework/my-session/answer",
        headers=student_headers,
        json={
            "pack_id": str(friday_pack.id),
            "exercise_id": "fri-2",
            "answer": {"answer_text": "I have got an apple"},
        },
    )
    assert f2.status_code == 200
    f2_data = f2.json()
    assert f2_data["is_correct"] is True
    assert f2_data["pack_completed"] is True
    assert f2_data["stars_earned"] == 12  # 2 exercise + 10 Friday bonus
    assert BADGE_FRIDAY_CHAMPION in f2_data["newly_unlocked_badges"]
    assert BADGE_FULL_WEEK in f2_data["newly_unlocked_badges"]

    # Confirm StudentGamificationStats persisted in PostgreSQL/SQLite
    stats_row = (
        await db_session.execute(
            select(StudentGamificationStats).where(
                StudentGamificationStats.student_id == student.id
            )
        )
    ).scalar_one()
    assert stats_row.total_stars == 13
    assert BADGE_FRIDAY_CHAMPION in stats_row.badges_json
    assert BADGE_FULL_WEEK in stats_row.badges_json
