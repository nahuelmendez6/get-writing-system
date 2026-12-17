"""Integration & unit tests for HW-BE-06 Celery Beat, alerts, Mirror View & families."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.celery_app import celery_app
from app.core.security import create_access_token
from app.homework.automation_service import HomeworkAutomationService
from app.homework.exercise_schemas import (
    FamilySummaryOutput,
    FamilySummaryRequest,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    FamilySummaryStatus,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    StudentConceptMastery,
    StudentGamificationStats,
    TeacherAlert,
    TeacherAlertType,
    UnitType,
    WeeklyClassLog,
    WeeklyFamilySummary,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)
from app.models.consumption import TokenUsageRecord


class _StubHomeworkAndFamilyAI:
    """Combined fake AI client for pack pre-generation and family summaries."""

    def __init__(self) -> None:
        self.pack_requests: list[HomeworkGenerationRequest] = []
        self.summary_requests: list[FamilySummaryRequest] = []

    async def generate_pack(
        self, request: HomeworkGenerationRequest
    ) -> HomeworkPackOutput:
        self.pack_requests.append(request)
        return HomeworkPackOutput.model_validate(
            {
                "pack_title": f"GET 3 {request.pack_type}",
                "estimated_minutes": 8,
                "model_used": "mock",
                "prompt_version": "hw_gen_v1.0",
                "token_usage": {
                    "input_tokens": 200,
                    "output_tokens": 120,
                    "total_tokens": 320,
                    "estimated_cost_eur": 0.0,
                    "estimated_cost_usd": 0.0,
                },
                "exercises": [
                    {
                        "exercise_id": "ex-1",
                        "archetype": "multiple_choice",
                        "curriculum_item_code": request.weekly_items[0].code,
                        "difficulty_band": request.difficulty_band,
                        "prompt": f"Nightly {request.pack_type} question?",
                        "hint": "Check the rule.",
                        "positive_feedback": "Well done!",
                        "options": ["mustn't", "don't have to"],
                        "correct_option_index": 0,
                    }
                ],
            }
        )

    async def generate_family_summary(
        self, request: FamilySummaryRequest
    ) -> FamilySummaryOutput:
        self.summary_requests.append(request)
        return FamilySummaryOutput.model_validate(
            {
                "what_we_worked_on": (
                    f"En {request.level_name} ({request.week_label}) hemos trabajado "
                    f"{', '.join(request.topics_covered)}."
                ),
                "effort_and_consistency": (
                    f"{request.student_first_name} ha practicado "
                    f"{request.days_practiced} días esta semana."
                ),
                "strengths_and_next_steps": (
                    "Seguiremos reforzando automáticamente los conceptos clave "
                    "la próxima semana."
                ),
                "home_tip_2min": (
                    f"En la cena, pregúntale a {request.student_first_name} dos "
                    "cosas que mustn't hacer en casa."
                ),
                "model_used": "mock",
                "prompt_version": "fam_sum_v1.0",
                "token_usage": {
                    "input_tokens": 150,
                    "output_tokens": 90,
                    "total_tokens": 240,
                    "estimated_cost_eur": 0.0001,
                    "estimated_cost_usd": 0.00012,
                },
            }
        )


async def _seed_automation_course(db_session: AsyncSession) -> dict[str, Any]:
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3 — Team Up Now 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
        session_minutes_target=10,
        exercises_per_daily_pack=1,
        exercises_per_friday_quiz=1,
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

    item_mustnt = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-MUSTNT",
        title="Mustn't vs Don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        common_traps=["Confundir mustn't con don't have to"],
        sort_order=1,
    )
    db_session.add(item_mustnt)
    await db_session.flush()

    teacher = User(
        email="teacher.auto@getidiomas.test",
        first_name="Sophie",
        full_name="Sophie Teacher",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    other_teacher = User(
        email="other.teacher@getidiomas.test",
        first_name="Mark",
        full_name="Mark Unassigned",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    s1 = User(
        email="lucas.auto@getidiomas.test",
        first_name="Lucas",
        full_name="Lucas SecretSurname",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    s2 = User(
        email="mia.auto@getidiomas.test",
        first_name="Mia",
        full_name="Mia ActiveStudent",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    s3 = User(
        email="hugo.auto@getidiomas.test",
        first_name="Hugo",
        full_name="Hugo InactiveStudent",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    db_session.add_all([teacher, other_teacher, s1, s2, s3])
    await db_session.flush()

    course = Course(
        code="GET3-AUTO",
        name="GET 3 Automation Pilot",
        level="GET_3",
        curriculum_profile_id=profile.id,
        auto_send_family_summary=False,
    )
    db_session.add(course)
    await db_session.flush()

    db_session.add(CourseTeacher(course_id=course.id, teacher_id=teacher.id))
    db_session.add_all(
        [
            CourseEnrollment(
                course_id=course.id,
                student_id=s1.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.SUPPORT,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=s2.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.CORE,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=s3.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.PLUS,
            ),
        ]
    )

    monday = date(2026, 10, 5)
    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=monday,
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log)
    await db_session.flush()
    db_session.add(
        WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item_mustnt.id)
    )

    # Lucas (s1): practiced Day 1 (3/4 wrong = 75% error -> high_error_student)
    # Mia (s2): practiced Day 1 (1 wrong -> 2/3 = 66.7% > 40% class error!)
    # Hugo (s3): 0 days practiced -> inactive_student!
    p1 = HomeworkPack(
        student_id=s1.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=monday,
        band_snapshot=LearningBand.SUPPORT,
        pack_title="Day 1",
        estimated_minutes=9,
        exercises_json=[
            {
                "exercise_id": "e1",
                "archetype": "multiple_choice",
                "curriculum_item_code": item_mustnt.code,
                "difficulty_band": "support",
                "prompt": "Pick one",
                "hint": "Use mustn't",
                "positive_feedback": "Good!",
                "options": ["mustn't", "don't have to"],
                "correct_option_index": 0,
            }
        ],
        status=HomeworkPackStatus.COMPLETED,
        completed_at=datetime.now(UTC),
    )
    p2 = HomeworkPack(
        student_id=s2.id,
        weekly_log_id=log.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=monday,
        band_snapshot=LearningBand.CORE,
        pack_title="Day 1",
        estimated_minutes=8,
        exercises_json=[],
        status=HomeworkPackStatus.COMPLETED,
        completed_at=datetime.now(UTC),
    )
    db_session.add_all([p1, p2])
    await db_session.flush()

    # Attempts: s1 has 3 errors / 4 total on item_mustnt (75% > 60%)
    db_session.add_all(
        [
            HomeworkAttempt(
                pack_id=p1.id,
                exercise_id="e1",
                curriculum_item_id=item_mustnt.id,
                student_answer_json={"selected_option_index": 1},
                is_correct=False,
                attempt_number=1,
                response_time_ms=1100,
            ),
            HomeworkAttempt(
                pack_id=p1.id,
                exercise_id="e1",
                curriculum_item_id=item_mustnt.id,
                student_answer_json={"selected_option_index": 1},
                is_correct=False,
                attempt_number=2,
                response_time_ms=1500,
            ),
            HomeworkAttempt(
                pack_id=p1.id,
                exercise_id="e2",
                curriculum_item_id=item_mustnt.id,
                student_answer_json={"selected_option_index": 1},
                is_correct=False,
                attempt_number=1,
                response_time_ms=900,
            ),
            HomeworkAttempt(
                pack_id=p1.id,
                exercise_id="e2",
                curriculum_item_id=item_mustnt.id,
                student_answer_json={"selected_option_index": 0},
                is_correct=True,
                attempt_number=2,
                response_time_ms=1000,
            ),
            # Mia (s2) also failed item_mustnt -> 2/3 students failed (66.7% > 40%)
            HomeworkAttempt(
                pack_id=p2.id,
                exercise_id="m1",
                curriculum_item_id=item_mustnt.id,
                student_answer_json={"selected_option_index": 1},
                is_correct=False,
                attempt_number=1,
                response_time_ms=1000,
            ),
        ]
    )

    # SRS mastery + Gamification for Lucas
    db_session.add(
        StudentConceptMastery(
            student_id=s1.id,
            curriculum_item_id=item_mustnt.id,
            mastery_score=32.0,
            consecutive_correct=0,
            total_attempts=4,
            total_errors=3,
            interval_days=1,
            next_review_at=datetime.now(UTC) + timedelta(days=1),
        )
    )
    db_session.add(
        StudentGamificationStats(
            student_id=s1.id,
            current_streak=2,
            longest_streak=3,
            total_stars=14,
            badges_json=["Primer paso"],
        )
    )
    await db_session.commit()

    return {
        "course": course,
        "log": log,
        "teacher": teacher,
        "other_teacher": other_teacher,
        "s1": s1,
        "s2": s2,
        "s3": s3,
        "item_mustnt": item_mustnt,
        "monday": monday,
    }


def test_celery_beat_schedule_europe_madrid_configured() -> None:
    """Verify Europe/Madrid timezone and all 4 scheduled weekly Beat jobs."""
    assert celery_app.conf.timezone == "Europe/Madrid"
    schedule = celery_app.conf.beat_schedule
    assert "homework-nightly-pack-pregeneration" in schedule
    assert "homework-midweek-teacher-alerts" in schedule
    assert "homework-endweek-teacher-alerts" in schedule
    assert "homework-sunday-family-summaries" in schedule


@pytest.mark.asyncio
async def test_nightly_pregeneration_alerts_and_sunday_family_summaries_idempotent(
    db_session: AsyncSession,
) -> None:
    """Verify nightly daily/Friday packs, 3 alert types, and Sunday summaries."""
    env = await _seed_automation_course(db_session)
    log: WeeklyClassLog = env["log"]
    monday: date = env["monday"]
    fake_ai = _StubHomeworkAndFamilyAI()

    # 1. Nightly job on Tuesday (day 2) -> daily packs for all 3 active students
    tue_res = await HomeworkAutomationService.run_nightly_pack_pregeneration(
        db_session,
        target_date=monday + timedelta(days=1),
        ai_client=fake_ai,
    )
    assert tue_res["day_index"] == 2
    assert tue_res["pack_kind"] == "daily"
    assert tue_res["packs_ready"] == 3

    # Nightly job on Friday (day 5) -> friday_quiz packs
    fri_res = await HomeworkAutomationService.run_nightly_pack_pregeneration(
        db_session,
        target_date=monday + timedelta(days=4),
        ai_client=fake_ai,
    )
    assert fri_res["day_index"] == 5
    assert fri_res["pack_kind"] == "friday_quiz"
    assert fri_res["packs_ready"] == 3

    # Saturday -> skipped_weekend
    sat_res = await HomeworkAutomationService.run_nightly_pack_pregeneration(
        db_session,
        target_date=monday + timedelta(days=5),
        ai_client=fake_ai,
    )
    assert sat_res["status"] == "skipped_weekend"

    # 2. Alert evaluation (midweek): inactive (Hugo), high_error_student (Lucas),
    # and high_error_group (class 66.7% > 40%)
    alert_res_1 = await HomeworkAutomationService.evaluate_weekly_alerts(
        db_session,
        weekly_log_id=log.id,
        mode="midweek",
    )
    assert alert_res_1["alerts_created"] == 3

    # Idempotency check: re-running creates 0 duplicates
    alert_res_2 = await HomeworkAutomationService.evaluate_weekly_alerts(
        db_session,
        weekly_log_id=log.id,
        mode="midweek",
    )
    assert alert_res_2["alerts_created"] == 0
    assert alert_res_2["alerts_updated"] == 3

    alerts = (await db_session.execute(select(TeacherAlert))).scalars().all()
    alert_types = {a.alert_type for a in alerts}
    assert alert_types == {
        TeacherAlertType.INACTIVE_STUDENT,
        TeacherAlertType.HIGH_ERROR_STUDENT,
        TeacherAlertType.HIGH_ERROR_GROUP,
    }

    # 3. Sunday family summaries: draft by default (auto_send=False) + BE-14 logged
    sum_res_1 = await HomeworkAutomationService.generate_weekly_family_summaries(
        db_session,
        weekly_log_id=log.id,
        ai_client=fake_ai,
    )
    assert sum_res_1["summaries_created"] == 3
    assert sum_res_1["summaries_skipped_existing"] == 0

    # Idempotency: re-running skips all 3
    sum_res_2 = await HomeworkAutomationService.generate_weekly_family_summaries(
        db_session,
        weekly_log_id=log.id,
        ai_client=fake_ai,
    )
    assert sum_res_2["summaries_created"] == 0
    assert sum_res_2["summaries_skipped_existing"] == 3

    summaries = (await db_session.execute(select(WeeklyFamilySummary))).scalars().all()
    assert len(summaries) == 3
    assert all(s.status == FamilySummaryStatus.DRAFT for s in summaries)

    be14_family_rows = (
        await db_session.execute(
            select(TokenUsageRecord).where(
                TokenUsageRecord.operation_type == "homework_family_summary"
            )
        )
    ).scalars().all()
    assert len(be14_family_rows) == 3


@pytest.mark.asyncio
async def test_dashboard_mirror_alerts_and_family_summary_endpoints_end_to_end(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Test all 8 HW-BE-06 endpoints, RBAC, immutability, and zero-PII parent view."""
    env = await _seed_automation_course(db_session)
    course: Course = env["course"]
    log: WeeklyClassLog = env["log"]
    teacher: User = env["teacher"]
    other_teacher: User = env["other_teacher"]
    s1: User = env["s1"]
    fake_ai = _StubHomeworkAndFamilyAI()

    await HomeworkAutomationService.evaluate_weekly_alerts(
        db_session, weekly_log_id=log.id, mode="midweek"
    )
    await HomeworkAutomationService.generate_weekly_family_summaries(
        db_session, weekly_log_id=log.id, ai_client=fake_ai
    )

    teacher_headers = {
        "Authorization": (
            f"Bearer {create_access_token(user_id=teacher.id, role=teacher.role)}"
        )
    }
    unassigned_token = create_access_token(
        user_id=other_teacher.id, role=other_teacher.role
    )
    unassigned_headers = {"Authorization": f"Bearer {unassigned_token}"}
    student_headers = {
        "Authorization": (
            f"Bearer {create_access_token(user_id=s1.id, role=s1.role)}"
        )
    }

    # 1. Dashboard endpoint + RBAC
    assert (
        await async_client.get(
            f"/api/v1/homework/courses/{course.id}/dashboard",
            headers=student_headers,
        )
    ).status_code == 403
    assert (
        await async_client.get(
            f"/api/v1/homework/courses/{course.id}/dashboard",
            headers=unassigned_headers,
        )
    ).status_code == 403

    dash_resp = await async_client.get(
        f"/api/v1/homework/courses/{course.id}/dashboard",
        params={"weekly_log_id": str(log.id)},
        headers=teacher_headers,
    )
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert len(dash["students"]) == 3
    assert len(dash["alerts"]) == 3
    lucas_row = next(r for r in dash["students"] if r["student_id"] == str(s1.id))
    assert lucas_row["learning_band"] == "support"
    assert lucas_row["days_practiced"] == 1
    assert len(lucas_row["days"]) == 5

    # 2. Student Mirror View
    mirror_resp = await async_client.get(
        f"/api/v1/homework/courses/{course.id}/students/{s1.id}/mirror",
        params={"weekly_log_id": str(log.id)},
        headers=teacher_headers,
    )
    assert mirror_resp.status_code == 200
    mirror = mirror_resp.json()
    assert mirror["learning_band"] == "support"
    assert len(mirror["packs"]) == 1
    assert len(mirror["packs"][0]["attempts"]) == 4
    assert mirror["packs"][0]["exercises_json"][0]["correct_option_index"] == 0
    assert len(mirror["srs_mastery"]) == 1
    assert mirror["srs_mastery"][0]["status_color"] == "red"

    # 3. Alerts list & resolve
    alerts_resp = await async_client.get(
        "/api/v1/homework/alerts",
        params={"course_id": str(course.id)},
        headers=teacher_headers,
    )
    assert alerts_resp.status_code == 200
    assert len(alerts_resp.json()) == 3
    alert_id = alerts_resp.json()[0]["id"]

    resolve_resp = await async_client.patch(
        f"/api/v1/homework/alerts/{alert_id}/resolve",
        headers=teacher_headers,
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["resolved_at"] is not None
    assert resolve_resp.json()["resolved_by"] == str(teacher.id)

    remaining_alerts = await async_client.get(
        "/api/v1/homework/alerts",
        params={"course_id": str(course.id)},
        headers=teacher_headers,
    )
    assert len(remaining_alerts.json()) == 2

    # 4. Family summaries list, edit (preserving immutable summary_json), send & open
    summaries_resp = await async_client.get(
        "/api/v1/homework/family-summaries",
        params={"course_id": str(course.id), "weekly_log_id": str(log.id)},
        headers=teacher_headers,
    )
    assert summaries_resp.status_code == 200
    lucas_sum = next(
        s for s in summaries_resp.json() if s["student_id"] == str(s1.id)
    )
    original_tip = lucas_sum["summary_json"]["home_tip_2min"]

    edited_blocks = {
        "what_we_worked_on": (
            "En GET 3 hemos practicado obligaciones y normas en clase."
        ),
        "effort_and_consistency": "Lucas empezó con muy buena actitud esta semana.",
        "strengths_and_next_steps": (
            "Reforzaremos mustn't vs don't have to la próxima semana."
        ),
        "home_tip_2min": (
            "Edición docente personalizada: practicad dos frases en la cena."
        ),
    }
    patch_resp = await async_client.patch(
        f"/api/v1/homework/family-summaries/{lucas_sum['id']}",
        headers=teacher_headers,
        json={"teacher_edited_json": edited_blocks, "status": "approved"},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["status"] == "approved"
    # Immutable original AI summary preserved!
    assert patched["summary_json"]["home_tip_2min"] == original_tip
    assert (
        patched["effective_summary"]["home_tip_2min"]
        == "Edición docente personalizada: practicad dos frases en la cena."
    )

    # Send family summary -> returns public share token, URL & WhatsApp text
    send_resp = await async_client.post(
        f"/api/v1/homework/family-summaries/{lucas_sum['id']}/send",
        headers=teacher_headers,
        json={"recipient_email": "familia@example.test"},
    )
    assert send_resp.status_code == 200
    sent_data = send_resp.json()
    assert sent_data["summary"]["status"] == "sent"
    assert sent_data["summary"]["sent_at"] is not None
    share_token = sent_data["share_token"]
    assert f"/family-report/{share_token}" in sent_data["share_url"]
    assert "Edición docente personalizada" in sent_data["whatsapp_text"]

    # 5. Public parent report endpoint increments open_count & hides PII / learning_band
    pub_1 = await async_client.get(f"/api/v1/homework/family-report/{share_token}")
    assert pub_1.status_code == 200
    pub_1_data = pub_1.json()
    assert pub_1_data["student_first_name"] == "Lucas"
    assert pub_1_data["open_count"] == 1
    assert pub_1_data["opened_at"] is not None
    assert (
        pub_1_data["summary"]["home_tip_2min"]
        == "Edición docente personalizada: practicad dos frases en la cena."
    )
    assert "learning_band" not in pub_1.text
    assert "SecretSurname" not in pub_1.text
    assert "lucas.auto@getidiomas.test" not in pub_1.text

    pub_2 = await async_client.get(f"/api/v1/homework/family-report/{share_token}")
    assert pub_2.status_code == 200
    assert pub_2.json()["open_count"] == 2

    # Unknown share token -> 404
    assert (
        await async_client.get("/api/v1/homework/family-report/invalid-token")
    ).status_code == 404


@pytest.mark.asyncio
async def test_teacher_can_view_and_edit_generated_homework_packs(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Teachers can list generated exercises, edit them, sync to same band, and validate."""
    env = await _seed_automation_course(db_session)
    course = env["course"]
    log = env["log"]
    teacher = env["teacher"]
    other_teacher = env["other_teacher"]
    s1, s2, s3 = env["s1"], env["s2"], env["s3"]
    item_mustnt = env["item_mustnt"]

    sample_ex = [
        {
            "exercise_id": "ex_mc_1",
            "archetype": "multiple_choice",
            "curriculum_item_code": item_mustnt.code,
            "difficulty_band": "core",
            "prompt": "Original AI prompt?",
            "hint": "Check obligation vs prohibition.",
            "explanation": "Use mustn't for prohibition.",
            "instruction_es": None,
            "positive_feedback": "Well done!",
            "audio_text": None,
            "options": ["mustn't", "don't have to", "can"],
            "correct_option_index": 0,
        }
    ]
    day_2_date = log.week_start_date + timedelta(days=1)
    p1 = HomeworkPack(
        student_id=s1.id,
        weekly_log_id=log.id,
        course_id=course.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=2,
        target_date=day_2_date,
        band_snapshot=LearningBand.CORE,
        pack_title="Day 2 Core",
        estimated_minutes=10,
        exercises_json=sample_ex,
        status=HomeworkPackStatus.READY,
    )
    p2 = HomeworkPack(
        student_id=s2.id,
        weekly_log_id=log.id,
        course_id=course.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=2,
        target_date=day_2_date,
        band_snapshot=LearningBand.CORE,
        pack_title="Day 2 Core",
        estimated_minutes=10,
        exercises_json=sample_ex,
        status=HomeworkPackStatus.READY,
    )
    p3_completed = HomeworkPack(
        student_id=s3.id,
        weekly_log_id=log.id,
        course_id=course.id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=2,
        target_date=day_2_date,
        band_snapshot=LearningBand.CORE,
        pack_title="Day 2 Core",
        estimated_minutes=10,
        exercises_json=sample_ex,
        status=HomeworkPackStatus.COMPLETED,
    )
    db_session.add_all([p1, p2, p3_completed])
    await db_session.commit()

    def _headers(user: User) -> dict[str, str]:
        tok = create_access_token(user_id=user.id, role=user.role)
        return {"Authorization": f"Bearer {tok}"}

    teacher_headers = _headers(teacher)
    other_headers = _headers(other_teacher)
    student_headers = _headers(s1)

    # RBAC: unassigned teacher & student blocked
    assert (
        await async_client.get(
            f"/api/v1/homework/courses/{course.id}/packs", headers=other_headers
        )
    ).status_code == 403
    assert (
        await async_client.get(
            f"/api/v1/homework/courses/{course.id}/packs", headers=student_headers
        )
    ).status_code == 403

    # Assigned teacher lists all generated packs for Day 2 with full exercise payloads
    list_resp = await async_client.get(
        f"/api/v1/homework/courses/{course.id}/packs",
        params={"weekly_log_id": str(log.id), "day_index": 2},
        headers=teacher_headers,
    )
    assert list_resp.status_code == 200, list_resp.text
    listed = list_resp.json()
    assert len(listed["packs"]) == 3
    assert listed["packs"][0]["exercises_json"][0]["prompt"] == "Original AI prompt?"

    # Invalid exercise payload rejected with 400 HOMEWORK_EXERCISE_VALIDATION_FAILED
    bad_edit = await async_client.patch(
        f"/api/v1/homework/packs/{p1.id}",
        headers=teacher_headers,
        json={
            "exercises": [
                {
                    **sample_ex[0],
                    "correct_option_index": 9,  # out of range
                }
            ],
            "apply_to_matching_band": False,
        },
    )
    assert bad_edit.status_code == 400
    assert (
        bad_edit.json()["detail"]["error_code"]
        == "HOMEWORK_EXERCISE_VALIDATION_FAILED"
    )

    # Editing a COMPLETED pack directly returns 409 PACK_ALREADY_COMPLETED
    completed_edit = await async_client.patch(
        f"/api/v1/homework/packs/{p3_completed.id}",
        headers=teacher_headers,
        json={"exercises": sample_ex},
    )
    assert completed_edit.status_code == 409
    assert completed_edit.json()["detail"]["error_code"] == "PACK_ALREADY_COMPLETED"

    # Valid edit with apply_to_matching_band=True updates p1 & p2, skips p3_completed
    updated_ex = [
        {
            **sample_ex[0],
            "prompt": "Edited by Teacher: You ___ shout in the library.",
            "hint": "Think about library rules.",
            "options": ["mustn't", "don't have to", "should"],
            "correct_option_index": 0,
        }
    ]
    ok_edit = await async_client.patch(
        f"/api/v1/homework/packs/{p1.id}",
        headers=teacher_headers,
        json={
            "pack_title": "Day 1 Core (Revisado)",
            "estimated_minutes": 12,
            "exercises": updated_ex,
            "apply_to_matching_band": True,
        },
    )
    assert ok_edit.status_code == 200, ok_edit.text
    edit_data = ok_edit.json()
    assert edit_data["pack"]["pack_title"] == "Day 1 Core (Revisado)"
    assert edit_data["pack"]["estimated_minutes"] == 12
    assert (
        edit_data["pack"]["exercises_json"][0]["prompt"]
        == "Edited by Teacher: You ___ shout in the library."
    )
    assert set(edit_data["updated_pack_ids"]) == {str(p1.id), str(p2.id)}
    assert edit_data["skipped_started_pack_ids"] == [str(p3_completed.id)]

    # Verify p2 was updated in DB while p3_completed stayed untouched
    await db_session.refresh(p2)
    await db_session.refresh(p3_completed)
    assert (
        p2.exercises_json[0]["prompt"]
        == "Edited by Teacher: You ___ shout in the library."
    )
    assert p3_completed.exercises_json[0]["prompt"] == "Original AI prompt?"
