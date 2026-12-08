"""Unit and integration tests for HW-BE-05 SRS Leitner engine & Friday Mini-Quiz."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.answer_service import HomeworkAnswerService
from app.homework.exercise_schemas import HomeworkGenerationRequest, HomeworkPackOutput
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    StudentConceptMastery,
    UnitType,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    generate_raw_access_token,
    hash_access_token,
)
from app.homework.repositories import WeeklyClassLogRepository
from app.homework.srs_service import (
    LEITNER_INTERVALS,
    SRSSelectorService,
    SRSService,
    compute_next_leitner_interval,
)
from app.homework.student_schemas import (
    HomeworkAnswerSubmitRequest,
    StudentAnswerPayload,
)
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)


def _dummy_pack_output(
    band: str,
    pack_type: str,
    item_codes: list[str],
) -> HomeworkPackOutput:
    exercises: list[dict[str, Any]] = []
    for idx, code in enumerate(item_codes, start=1):
        exercises.append(
            {
                "exercise_id": f"ex-{idx}",
                "archetype": "multiple_choice",
                "curriculum_item_code": code,
                "difficulty_band": band,
                "prompt": f"Practice question {idx} for {code}?",
                "hint": "Check the grammar rule.",
                "positive_feedback": "Well done!",
                "options": ["right option", "wrong option"],
                "correct_option_index": 0,
            }
        )
    return HomeworkPackOutput.model_validate(
        {
            "pack_title": f"GET 3 {pack_type}",
            "estimated_minutes": 8,
            "exercises": exercises,
            "model_used": "mock",
            "prompt_version": "hw_gen_v1.0",
            "token_usage": {
                "input_tokens": 200,
                "output_tokens": 150,
                "total_tokens": 350,
                "estimated_cost_eur": 0.0,
                "estimated_cost_usd": 0.0,
            },
        }
    )


async def _seed_srs_env(db_session: AsyncSession) -> dict[str, Any]:
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3 — Team Up Now 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
        session_minutes_target=10,
        exercises_per_daily_pack=4,
        exercises_per_friday_quiz=4,
        allowed_archetypes=["multiple_choice"],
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

    item_recycled = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U1-DAYS",
        title="Days of the week",
        item_type=CurriculumItemType.VOCABULARY,
        sort_order=1,
    )
    item_mustnt = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-MUSTNT",
        title="Mustn't vs Don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        recycles_item_codes=["GET3-U1-DAYS"],
        sort_order=2,
    )
    item_jobs = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-JOBS",
        title="Jobs Vocabulary",
        item_type=CurriculumItemType.VOCABULARY,
        recycles_item_codes=["GET3-U1-DAYS"],
        sort_order=3,
    )
    item_why = CurriculumItem(
        unit_id=unit.id,
        code="GET3-BM2-WHY-BECAUSE",
        title="Why / Because",
        item_type=CurriculumItemType.BRIDGING,
        sort_order=4,
    )
    db_session.add_all([item_recycled, item_mustnt, item_jobs, item_why])
    await db_session.flush()

    teacher = User(
        email="teacher.srs@getidiomas.test",
        first_name="Sophie",
        full_name="Sophie Teacher",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    student = User(
        email="student.srs@getidiomas.test",
        first_name="Diego",
        full_name="Diego Student",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    db_session.add_all([teacher, student])
    await db_session.flush()

    course = Course(
        code="GET3-SRS",
        name="GET 3 SRS Course",
        level="GET_3",
        curriculum_profile_id=profile.id,
    )
    db_session.add(course)
    await db_session.flush()

    db_session.add(
        CourseEnrollment(
            course_id=course.id,
            student_id=student.id,
            status=EnrollmentStatus.ACTIVE,
            learning_band=LearningBand.CORE,
        )
    )

    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 10, 5),  # Monday
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log)
    await db_session.flush()
    for item in (item_mustnt, item_jobs, item_why):
        db_session.add(
            WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item.id)
        )
    await db_session.commit()

    return {
        "profile": profile,
        "course": course,
        "log": log,
        "teacher": teacher,
        "student": student,
        "item_recycled": item_recycled,
        "item_mustnt": item_mustnt,
        "item_jobs": item_jobs,
        "item_why": item_why,
    }


def test_leitner_sm2_interval_progression_hint_and_failure_reset() -> None:
    """Verify exact Leitner ladder 1->3->7->14->30, 2nd-try=2, and fail=1 reset."""
    assert tuple(compute_next_leitner_interval(i) for i in range(1, 7)) == (
        1,
        3,
        7,
        14,
        30,
        30,
    )
    assert LEITNER_INTERVALS == (1, 3, 7, 14, 30)

    t0 = datetime(2026, 10, 5, 10, 0, tzinfo=UTC)
    mastery = StudentConceptMastery(
        student_id=uuid.uuid4(),
        curriculum_item_id=uuid.uuid4(),
        mastery_score=50.0,
        consecutive_correct=0,
        total_attempts=0,
        total_errors=0,
        interval_days=1,
        next_review_at=t0,
        last_practiced_at=None,
    )

    # 5 consecutive 1st-attempt successes advance 1 -> 3 -> 7 -> 14 -> 30
    expected_intervals = [1, 3, 7, 14, 30]
    for step, exp_days in enumerate(expected_intervals, start=1):
        now = t0 + timedelta(days=step)
        SRSService.apply_finalized_outcome(
            mastery,
            is_correct=True,
            attempt_number=1,
            practiced_at=now,
        )
        assert mastery.consecutive_correct == step
        assert mastery.interval_days == exp_days
        assert mastery.next_review_at == now + timedelta(days=exp_days)

    assert mastery.mastery_score == 100.0

    # 2nd-attempt success (with hint): neutral mastery_score, interval_days = 2
    t_hint = t0 + timedelta(days=10)
    SRSService.apply_finalized_outcome(
        mastery,
        is_correct=True,
        attempt_number=2,
        practiced_at=t_hint,
    )
    assert mastery.mastery_score == 100.0
    assert mastery.interval_days == 2
    assert mastery.next_review_at == t_hint + timedelta(days=2)

    # Final failure: mastery drops, consecutive_correct = 0, interval_days = 1
    t_fail = t0 + timedelta(days=12)
    SRSService.apply_finalized_outcome(
        mastery,
        is_correct=False,
        attempt_number=2,
        practiced_at=t_fail,
    )
    assert mastery.mastery_score == 82.0
    assert mastery.consecutive_correct == 0
    assert mastery.interval_days == 1
    assert mastery.next_review_at == t_fail + timedelta(days=1)


@pytest.mark.asyncio
async def test_mastery_uniqueness_and_srs_selector_priority_order(
    db_session: AsyncSession,
) -> None:
    """Verify (student, item) uniqueness and lowest-mastery-first due selection."""
    env = await _seed_srs_env(db_session)
    student_id = env["student"].id
    mustnt_id, mustnt_code = env["item_mustnt"].id, env["item_mustnt"].code
    jobs_id, jobs_code = env["item_jobs"].id, env["item_jobs"].code
    why_id = env["item_why"].id
    recycled_code = env["item_recycled"].code

    now = datetime(2026, 10, 7, 12, 0, tzinfo=UTC)

    # Create 2 due items (weakest first) + 1 future non-due item
    db_session.add_all(
        [
            StudentConceptMastery(
                student_id=student_id,
                curriculum_item_id=jobs_id,
                mastery_score=60.0,
                consecutive_correct=1,
                interval_days=1,
                next_review_at=now - timedelta(hours=2),
            ),
            StudentConceptMastery(
                student_id=student_id,
                curriculum_item_id=mustnt_id,
                mastery_score=25.0,
                consecutive_correct=0,
                interval_days=1,
                next_review_at=now - timedelta(hours=1),
            ),
            StudentConceptMastery(
                student_id=student_id,
                curriculum_item_id=why_id,
                mastery_score=10.0,
                consecutive_correct=0,
                interval_days=7,
                next_review_at=now + timedelta(days=5),  # NOT due yet
            ),
        ]
    )
    await db_session.commit()

    # Duplicate (student_id, curriculum_item_id) must raise IntegrityError
    db_session.add(
        StudentConceptMastery(
            student_id=student_id,
            curriculum_item_id=mustnt_id,
            mastery_score=50.0,
            next_review_at=now,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # SRSSelectorService selects due weakest first + 1 recycled opener from week
    selected = await SRSSelectorService.get_review_items(
        db_session,
        student_id=student_id,
        weekly_item_ids=[mustnt_id, jobs_id, why_id],
        limit=3,
        reference_time=now,
    )
    assert [item.code for item in selected] == [
        mustnt_code,  # due, mastery 25.0 (weakest)
        jobs_code,  # due, mastery 60.0
        recycled_code,  # recall opener from recycles_item_codes
    ]


@pytest.mark.asyncio
async def test_tuesday_error_automatically_included_in_wednesday_pack(
    db_session: AsyncSession,
) -> None:
    """AC1: A final error on Tuesday automatically includes that item on Wednesday."""
    env = await _seed_srs_env(db_session)
    student: User = env["student"]
    log: WeeklyClassLog = env["log"]
    item_mustnt: CurriculumItem = env["item_mustnt"]

    tuesday = date(2026, 10, 6)  # Day 2
    tuesday_pack = HomeworkPack(
        student_id=student.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=2,
        target_date=tuesday,
        band_snapshot=LearningBand.CORE,
        pack_title="Tuesday Practice",
        estimated_minutes=8,
        exercises_json=[
            {
                "exercise_id": "tue-1",
                "archetype": "multiple_choice",
                "curriculum_item_code": item_mustnt.code,
                "difficulty_band": "core",
                "prompt": "You ___ shout in class.",
                "hint": "Not allowed = mustn't.",
                "positive_feedback": "Well done!",
                "options": ["mustn't", "don't have to"],
                "correct_option_index": 0,
            }
        ],
        status=HomeworkPackStatus.READY,
    )
    db_session.add(tuesday_pack)
    await db_session.commit()

    # Fail Attempt 1 and Attempt 2 on Tuesday (final error!)
    wrong_payload = HomeworkAnswerSubmitRequest(
        pack_id=tuesday_pack.id,
        exercise_id="tue-1",
        answer=StudentAnswerPayload(selected_option_index=1),
        response_time_ms=1200,
    )
    res1 = await HomeworkAnswerService._submit_for_student_and_pack(
        db_session,
        student=student,
        pack=tuesday_pack,
        payload=wrong_payload,
        practice_date=tuesday,
    )
    assert res1.allow_retry is True

    res2 = await HomeworkAnswerService._submit_for_student_and_pack(
        db_session,
        student=student,
        pack=tuesday_pack,
        payload=wrong_payload,
        practice_date=tuesday,
    )
    assert res2.is_correct is False
    assert res2.allow_retry is False

    # Verify StudentConceptMastery recorded interval_days=1 due Wednesday
    mastery = (
        await db_session.execute(
            select(StudentConceptMastery).where(
                StudentConceptMastery.student_id == student.id,
                StudentConceptMastery.curriculum_item_id == item_mustnt.id,
            )
        )
    ).scalar_one()
    assert mastery.interval_days == 1
    assert mastery.consecutive_correct == 0
    assert mastery.mastery_score == 32.0

    # Generate Wednesday (day_index=3, 2026-10-07) pack and inspect AI request
    captured_requests: list[HomeworkGenerationRequest] = []

    class _SpyAI:
        async def generate_pack(
            self, request: HomeworkGenerationRequest
        ) -> HomeworkPackOutput:
            captured_requests.append(request)
            return _dummy_pack_output(
                band=request.difficulty_band,
                pack_type=request.pack_type,
                item_codes=[i.code for i in request.weekly_items]
                + [i.code for i in request.srs_review_items[:1]],
            )

    loaded_log = await WeeklyClassLogRepository.get_by_id_with_course_and_items(
        db_session, log_id=log.id
    )
    assert loaded_log is not None
    assert loaded_log.course is not None

    wed_pack = await HomeworkPackGenerationService.ensure_day_pack_for_student(
        db_session,
        weekly_log=loaded_log,
        course=loaded_log.course,
        student_id=student.id,
        learning_band=LearningBand.CORE,
        day_index=3,
        ai_client=_SpyAI(),
    )
    assert wed_pack is not None
    assert wed_pack.status == HomeworkPackStatus.READY
    assert len(captured_requests) == 1
    wed_srs_codes = [i.code for i in captured_requests[0].srs_review_items]
    assert item_mustnt.code in wed_srs_codes
    assert wed_srs_codes[0] == item_mustnt.code


@pytest.mark.asyncio
async def test_friday_mini_quiz_classification_lo_que_dominas_vs_repasar(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """AC2: Friday Mini-Quiz persists score, lo_que_dominas, and lo_que_repasar."""
    env = await _seed_srs_env(db_session)
    student: User = env["student"]
    log: WeeklyClassLog = env["log"]
    item_mustnt: CurriculumItem = env["item_mustnt"]
    item_jobs: CurriculumItem = env["item_jobs"]
    item_why: CurriculumItem = env["item_why"]

    # Seed earlier daily pack attempts:
    # - item_jobs: 3/3 correct during week + 1/1 Friday = 100% -> lo_que_dominas
    # - item_why: 3/4 correct during week + 1/1 Friday = 4/5 = 80.0% -> lo_que_dominas
    # - item_mustnt: 1/2 during week + 0/1 Friday = 1/3 = 33.3% -> lo_que_repasar
    daily_pack = HomeworkPack(
        student_id=student.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.CORE,
        pack_title="Day 1",
        estimated_minutes=8,
        exercises_json=[],
        status=HomeworkPackStatus.COMPLETED,
        completed_at=datetime.now(UTC),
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
        exercises_json=[
            {
                "exercise_id": "fq-1",
                "archetype": "multiple_choice",
                "curriculum_item_code": item_jobs.code,
                "difficulty_band": "core",
                "prompt": "Jobs Q1",
                "hint": "Hidden",
                "positive_feedback": "Great!",
                "options": ["nurse", "table"],
                "correct_option_index": 0,
            },
            {
                "exercise_id": "fq-2",
                "archetype": "multiple_choice",
                "curriculum_item_code": item_why.code,
                "difficulty_band": "core",
                "prompt": "Why/Because Q2",
                "hint": "Hidden",
                "positive_feedback": "Great!",
                "options": ["Because I was ill.", "On Monday."],
                "correct_option_index": 0,
            },
            {
                "exercise_id": "fq-3",
                "archetype": "multiple_choice",
                "curriculum_item_code": item_mustnt.code,
                "difficulty_band": "core",
                "prompt": "Mustn't Q3",
                "hint": "Hidden",
                "positive_feedback": "Great!",
                "options": ["mustn't", "don't have to"],
                "correct_option_index": 0,
            },
        ],
        status=HomeworkPackStatus.READY,
    )
    db_session.add_all([daily_pack, friday_pack])
    await db_session.flush()

    # Prior weekly attempts
    prior_attempts = [
        # item_jobs: 3 correct
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-j1",
            curriculum_item_id=item_jobs.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=1,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-j2",
            curriculum_item_id=item_jobs.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=1,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-j3",
            curriculum_item_id=item_jobs.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=1,
            response_time_ms=1000,
        ),
        # item_why: 3 correct, 1 wrong (3/4; with Friday correct -> 4/5 = 80%)
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-w1",
            curriculum_item_id=item_why.id,
            student_answer_json={},
            is_correct=False,
            attempt_number=1,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-w1",
            curriculum_item_id=item_why.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=2,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-w2",
            curriculum_item_id=item_why.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=1,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-w3",
            curriculum_item_id=item_why.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=1,
            response_time_ms=1000,
        ),
        # item_mustnt: 1 correct, 1 wrong (with Friday wrong -> 1/3 = 33.3%)
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-m1",
            curriculum_item_id=item_mustnt.id,
            student_answer_json={},
            is_correct=False,
            attempt_number=1,
            response_time_ms=1000,
        ),
        HomeworkAttempt(
            pack_id=daily_pack.id,
            exercise_id="d-m1",
            curriculum_item_id=item_mustnt.id,
            student_answer_json={},
            is_correct=True,
            attempt_number=2,
            response_time_ms=1000,
        ),
    ]
    db_session.add_all(prior_attempts)

    raw_token = generate_raw_access_token()
    db_session.add(
        WeeklyAccessToken(
            student_id=student.id,
            weekly_log_id=log.id,
            token_hash=hash_access_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(days=10),
        )
    )
    await db_session.commit()

    # Answer all 3 Friday Mini-Quiz questions (2 right, 1 wrong -> 66.7% quiz score)
    r1 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(friday_pack.id),
            "exercise_id": "fq-1",
            "answer": {"selected_option_index": 0},
        },
    )
    assert r1.status_code == 200
    assert r1.json()["friday_quiz_result"] is None

    r2 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(friday_pack.id),
            "exercise_id": "fq-2",
            "answer": {"selected_option_index": 0},
        },
    )
    assert r2.status_code == 200
    assert r2.json()["friday_quiz_result"] is None

    r3 = await async_client.post(
        f"/api/v1/homework/session/{raw_token}/answer",
        json={
            "pack_id": str(friday_pack.id),
            "exercise_id": "fq-3",
            "answer": {"selected_option_index": 1},  # wrong!
        },
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["pack_completed"] is True
    quiz_res = d3["friday_quiz_result"]
    assert quiz_res is not None
    assert quiz_res["correct_count"] == 2
    assert quiz_res["total_count"] == 3
    assert quiz_res["total_score_pct"] == 66.7

    dominas_codes = [
        item["curriculum_item_code"] for item in quiz_res["lo_que_dominas"]
    ]
    repasar_codes = [
        item["curriculum_item_code"] for item in quiz_res["lo_que_repasar"]
    ]
    assert dominas_codes == [item_jobs.code, item_why.code]
    assert repasar_codes == [item_mustnt.code]

    # Verify GET /session/{token}?day_index=5 exposes persisted friday_quiz_result
    session_resp = await async_client.get(
        f"/api/v1/homework/session/{raw_token}",
        params={"day_index": 5},
    )
    assert session_resp.status_code == 200
    s_pack = session_resp.json()["active_pack"]
    assert s_pack["friday_quiz_result"]["total_score_pct"] == 66.7
    assert "learning_band" not in session_resp.text
