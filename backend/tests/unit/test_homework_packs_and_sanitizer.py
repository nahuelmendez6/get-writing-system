"""Unit tests for HW-BE-03 models, student sanitizer, ai_client, and pack batching."""

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.ai_client import HomeworkAIServiceClient, HomeworkAIServiceError
from app.homework.exercise_schemas import (
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkTokenUsage,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    UnitType,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    compute_day_index_for_date,
    generate_raw_access_token,
    hash_access_token,
)
from app.homework.student_schemas import (
    StudentMultipleChoicePublicSchema,
    sanitize_exercise_for_student,
    sanitize_pack_for_student,
)
from app.models.academic import (
    Course,
    CourseEnrollment,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)
from app.models.consumption import TokenUsageRecord

FORBIDDEN_STUDENT_KEYS: frozenset[str] = frozenset(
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


def _collect_all_keys(obj: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_all_keys(item))
    return keys


def _sample_all_7_exercises(band: str = "core") -> list[dict[str, Any]]:
    return [
        {
            "exercise_id": "ex-1",
            "archetype": "multiple_choice",
            "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
            "difficulty_band": band,
            "prompt": "Choose the right word: Have we got ___ lemonade?",
            "hint": "Use 'any' in questions.",
            "positive_feedback": "Well done!",
            "audio_text": "Have we got any lemonade?",
            "options": ["some", "any", "a"],
            "correct_option_index": 1,
        },
        {
            "exercise_id": "ex-2",
            "archetype": "dialogue_response",
            "curriculum_item_code": "GET3-BM1-FUNC-SHOP",
            "difficulty_band": band,
            "prompt": "Choose the best answer for the customer.",
            "hint": "Use a polite shop request.",
            "positive_feedback": "Brilliant British politeness!",
            "audio_text": "Can I help you?",
            "speaker_name": "Shopkeeper",
            "speaker_line": "Hello! Can I help you?",
            "options": [
                "Yes, can I have a bottle of water, please?",
                "Yes, I am ten years old.",
                "No, it is on Monday.",
            ],
            "correct_option_index": 0,
        },
        {
            "exercise_id": "ex-3",
            "archetype": "fill_blank_bank",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": band,
            "prompt": "Complete the rule.",
            "hint": "Not allowed = mustn't.",
            "positive_feedback": "Spot on!",
            "audio_text": None,
            "sentence_template": "You ___ run in the museum.",
            "word_bank": ["mustn't", "don't have to", "can"],
            "accepted_answers": ["mustn't", "must not"],
            "allow_free_typing": False,
        },
        {
            "exercise_id": "ex-4",
            "archetype": "word_unscramble",
            "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
            "difficulty_band": band,
            "prompt": "Put the words in the right order.",
            "hint": "Start with 'Can I'.",
            "positive_feedback": "Super sentence!",
            "audio_text": None,
            "scrambled_tokens": ["please?", "some", "have", "Can I", "crisps,"],
            "accepted_sentences": ["Can I have some crisps, please?"],
        },
        {
            "exercise_id": "ex-5",
            "archetype": "bucket_sort",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": band,
            "prompt": "Sort each rule into Not Allowed or Not Necessary.",
            "hint": "Think: is it forbidden or optional?",
            "positive_feedback": "You know the difference!",
            "audio_text": None,
            "bucket_a_label": "Not Allowed (mustn't)",
            "bucket_b_label": "Not Necessary (don't have to)",
            "items": [
                {"text": "Shout in the library", "correct_bucket": "A"},
                {"text": "Wear a uniform on Sunday", "correct_bucket": "B"},
                {"text": "Touch the hot oven", "correct_bucket": "A"},
            ],
        },
        {
            "exercise_id": "ex-6",
            "archetype": "short_text_cloze",
            "curriculum_item_code": "GET3-BM4-READ-STORY",
            "difficulty_band": band,
            "prompt": "Read the short story and complete the gaps.",
            "hint": "Check the past tense verbs.",
            "positive_feedback": "Fantastic reading!",
            "audio_text": None,
            "text": "Yesterday Mia [1] to the park and saw [2] in a tree.",
            "gaps": [
                {
                    "gap_number": 1,
                    "options": ["went", "go", "going"],
                    "accepted_answers": ["went"],
                    "max_words": 1,
                },
                {
                    "gap_number": 2,
                    "options": None,
                    "accepted_answers": ["a small bird", "small bird"],
                    "max_words": 3,
                },
            ],
        },
        {
            "exercise_id": "ex-7",
            "archetype": "phonics_sound_match",
            "curriculum_item_code": "GET3-PHON-SH",
            "difficulty_band": band,
            "prompt": "Listen and pick the word with the 'sh' sound.",
            "hint": "Listen to the beginning of the word.",
            "positive_feedback": "Great ears!",
            "audio_text": "shop",
            "target_phoneme": "/ʃ/",
            "audio_asset_key": "phonics/sh_shop.mp3",
            "options": ["shop", "cat", "dog"],
            "correct_option_index": 0,
        },
    ]


def _make_pack_output(
    band: str = "core",
    pack_title: str = "GET 3 — Daily Practice",
) -> HomeworkPackOutput:
    return HomeworkPackOutput.model_validate(
        {
            "pack_title": pack_title,
            "estimated_minutes": 9,
            "exercises": _sample_all_7_exercises(band=band),
            "model_used": "gemini-3.5-flash",
            "prompt_version": "hw_gen_v1.0",
            "token_usage": {
                "input_tokens": 1100,
                "output_tokens": 650,
                "total_tokens": 1750,
                "estimated_cost_eur": 0.0009,
                "estimated_cost_usd": 0.001,
            },
        }
    )


class FakeAIClient:
    """In-memory spy implementing HomeworkAIClientProtocol."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.requests: list[HomeworkGenerationRequest] = []

    async def generate_pack(
        self, request: HomeworkGenerationRequest
    ) -> HomeworkPackOutput:
        self.requests.append(request)
        if self.fail:
            raise HomeworkAIServiceError("Simulated ai_service outage", status_code=503)
        return _make_pack_output(
            band=request.difficulty_band,
            pack_title=f"GET 3 {request.pack_type} ({request.difficulty_band})",
        )


async def _seed_published_course(
    db_session: AsyncSession,
) -> tuple[Course, WeeklyClassLog, list[CurriculumItem], list[User]]:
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

    item_recycled = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U1-VOCAB-DAYS",
        title="Days of the week",
        item_type=CurriculumItemType.VOCABULARY,
        target_content={"words": ["Monday", "Tuesday"]},
        sort_order=1,
    )
    item_weekly = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U2-GRAM-SOME-ANY",
        title="Some and Any",
        item_type=CurriculumItemType.GRAMMAR,
        target_content={"structures": ["there is some", "there isn't any"]},
        recycles_item_codes=["GET3-U1-VOCAB-DAYS"],
        sort_order=2,
    )
    item_srs_custom = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-GRAM-MUSTNT",
        title="Mustn't vs Don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        target_content={"rules": ["mustn't", "don't have to"]},
        sort_order=3,
    )
    db_session.add_all([item_recycled, item_weekly, item_srs_custom])
    await db_session.flush()

    teacher = User(
        email="teacher@getidiomas.test",
        first_name="Sophie",
        full_name="Sophie Teacher",
        password_hash="hashed",
        role=UserRole.TEACHER,
    )
    s_core_1 = User(
        email="leo@getidiomas.test",
        first_name="Leo",
        full_name="Leo Garcia",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    s_core_2 = User(
        email="mia@getidiomas.test",
        first_name="Mia",
        full_name="Mia Perez",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    s_support = User(
        email="hugo@getidiomas.test",
        first_name="Hugo",
        full_name="Hugo Lopez",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    s_inactive = User(
        email="inactive@getidiomas.test",
        first_name="Inactive",
        full_name="Inactive Student",
        password_hash="hashed",
        role=UserRole.STUDENT,
    )
    db_session.add_all([teacher, s_core_1, s_core_2, s_support, s_inactive])
    await db_session.flush()

    course = Course(
        code="GET3-MON",
        name="GET 3 Monday 17:40",
        level="GET_3",
        curriculum_profile_id=profile.id,
    )
    db_session.add(course)
    await db_session.flush()

    db_session.add_all(
        [
            CourseEnrollment(
                course_id=course.id,
                student_id=s_core_1.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.CORE,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=s_core_2.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.CORE,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=s_support.id,
                status=EnrollmentStatus.ACTIVE,
                learning_band=LearningBand.SUPPORT,
            ),
            CourseEnrollment(
                course_id=course.id,
                student_id=s_inactive.id,
                status=EnrollmentStatus.INACTIVE,
                learning_band=LearningBand.PLUS,
            ),
        ]
    )
    await db_session.flush()

    log = WeeklyClassLog(
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 10, 5),
        teacher_notes="Focus on polite shop requests",
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log)
    await db_session.flush()
    db_session.add(
        WeeklyLogItem(weekly_log_id=log.id, curriculum_item_id=item_weekly.id)
    )
    await db_session.commit()

    return (
        course,
        log,
        [item_recycled, item_weekly, item_srs_custom],
        [s_core_1, s_core_2, s_support, s_inactive],
    )


def test_student_exercise_sanitizer_strips_all_solutions_and_bands() -> None:
    """All 7 archetypes must strip answer keys and difficulty_band completely."""
    raw_exercises = _sample_all_7_exercises(band="plus")
    for raw in raw_exercises:
        sanitized = sanitize_exercise_for_student(raw)
        dumped = sanitized.model_dump(mode="json")
        present_keys = _collect_all_keys(dumped)
        leaked = present_keys.intersection(FORBIDDEN_STUDENT_KEYS)
        assert not leaked, f"Leaked forbidden keys {leaked} in {raw['archetype']}"

    # Verify extra="forbid" blocks accidental answer injection
    with pytest.raises(ValidationError):
        StudentMultipleChoicePublicSchema.model_validate(
            {
                "exercise_id": "ex-1",
                "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
                "prompt": "Pick one",
                "options": ["a", "b"],
                "correct_option_index": 0,
            }
        )


def test_sanitize_pack_for_student_never_exposes_band_snapshot() -> None:
    """StudentHomeworkPackPublicSchema must omit band_snapshot and token_usage."""
    pack = HomeworkPack(
        id=uuid.uuid4(),
        student_id=uuid.uuid4(),
        weekly_log_id=uuid.uuid4(),
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.SUPPORT,
        pack_title="GET 3 Daily",
        estimated_minutes=8,
        exercises_json=_sample_all_7_exercises(band="support"),
        prompt_version="hw_gen_v1.0",
        model_used="gemini-3.5-flash",
        status=HomeworkPackStatus.READY,
    )
    dto = sanitize_pack_for_student(pack)
    dumped = dto.model_dump(mode="json")
    present_keys = _collect_all_keys(dumped)
    assert not present_keys.intersection(FORBIDDEN_STUDENT_KEYS)
    assert "token_usage_json" not in present_keys
    assert len(dto.exercises) == 7


@pytest.mark.asyncio
async def test_homework_pack_and_token_uniqueness_constraints(
    db_session: AsyncSession,
) -> None:
    """Verify unique constraints on (weekly_log, student, day_index) and token_hash."""
    _, log, _, students = await _seed_published_course(db_session)
    student_id = students[0].id
    log_id = log.id

    pack_1 = HomeworkPack(
        student_id=student_id,
        weekly_log_id=log_id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.CORE,
        status=HomeworkPackStatus.READY,
    )
    db_session.add(pack_1)
    await db_session.commit()

    duplicate_pack = HomeworkPack(
        student_id=student_id,
        weekly_log_id=log_id,
        pack_type=HomeworkPackKind.DAILY,
        day_index=1,
        target_date=date(2026, 10, 5),
        band_snapshot=LearningBand.CORE,
        status=HomeworkPackStatus.READY,
    )
    db_session.add(duplicate_pack)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    raw_tok = generate_raw_access_token()
    assert len(raw_tok) >= 32
    tok_hash = hash_access_token(raw_tok)
    assert len(tok_hash) == 64

    token_1 = WeeklyAccessToken(
        student_id=student_id,
        weekly_log_id=log_id,
        token_hash=tok_hash,
        expires_at=datetime.now(UTC) + timedelta(days=10),
    )
    db_session.add(token_1)
    await db_session.commit()

    duplicate_token = WeeklyAccessToken(
        student_id=student_id,
        weekly_log_id=log_id,
        token_hash=hash_access_token(generate_raw_access_token()),
        expires_at=datetime.now(UTC) + timedelta(days=10),
    )
    db_session.add(duplicate_token)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_ai_client_success_and_error_handling() -> None:
    """Verify HomeworkAIServiceClient sends headers, parses output, handles errors."""
    captured: dict[str, Any] = {}
    sample_output = _make_pack_output(band="core")

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("X-Internal-API-Key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=sample_output.model_dump(mode="json"))

    client = HomeworkAIServiceClient(
        base_url="http://ai-service.internal:8001",
        internal_api_key="super-secret-internal-key",
        timeout_seconds=10.0,
        transport=httpx.MockTransport(_ok_handler),
    )
    gen_req = HomeworkGenerationRequest.model_validate(
        {
            "profile": {
                "code": "GET_3",
                "name": "GET 3",
                "age_min": 8,
                "age_max": 10,
                "cefr_level": "A1+",
                "allowed_archetypes": ["multiple_choice"],
            },
            "pack_type": "daily",
            "difficulty_band": "core",
            "weekly_items": [
                {
                    "code": "GET3-U2-GRAM-SOME-ANY",
                    "title": "Some and Any",
                    "item_type": "grammar",
                }
            ],
            "exercise_count": 7,
        }
    )

    output = await client.generate_pack(gen_req)
    assert output.model_used == "gemini-3.5-flash"
    assert captured["url"] == "http://ai-service.internal:8001/internal/homework/generate"
    assert captured["api_key"] == "super-secret-internal-key"
    assert captured["body"]["difficulty_band"] == "core"

    # 502 error -> retryable HomeworkAIServiceError
    err_client = HomeworkAIServiceClient(
        base_url="http://ai-service.internal:8001",
        transport=httpx.MockTransport(lambda _r: httpx.Response(502, json={"err": 1})),
    )
    with pytest.raises(HomeworkAIServiceError) as exc_info:
        await err_client.generate_pack(gen_req)
    assert exc_info.value.retryable is True
    assert exc_info.value.status_code == 502

    # Timeout -> retryable HomeworkAIServiceError
    def _timeout_handler(_r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = HomeworkAIServiceClient(
        base_url="http://ai-service.internal:8001",
        transport=httpx.MockTransport(_timeout_handler),
    )
    with pytest.raises(HomeworkAIServiceError) as timeout_exc:
        await timeout_client.generate_pack(gen_req)
    assert timeout_exc.value.retryable is True

    # Invalid output payload -> non-retryable HomeworkAIServiceError
    bad_client = HomeworkAIServiceClient(
        base_url="http://ai-service.internal:8001",
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"bad": 1})),
    )
    with pytest.raises(HomeworkAIServiceError) as bad_exc:
        await bad_client.generate_pack(gen_req)
    assert bad_exc.value.retryable is False


@pytest.mark.asyncio
async def test_generate_initial_weekly_packs_reuses_bands_and_is_idempotent(
    db_session: AsyncSession,
) -> None:
    """Verify band-level AI caching, BE-14 logging, active-only, and idempotency."""
    _, log, _, students = await _seed_published_course(db_session)
    fake_ai = FakeAIClient()

    # Run 1: 3 active students (2 core + 1 support); 1 inactive excluded
    batch_1 = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=fake_ai,
    )
    assert batch_1.status == "completed"
    assert batch_1.students_total == 3
    assert batch_1.tokens_created == 3
    assert batch_1.tokens_reused == 0
    assert batch_1.packs_created == 3
    assert batch_1.packs_skipped_existing == 0
    assert batch_1.packs_failed == 0
    # Cost optimization: 2 core students share 1 AI call + 1 support call = 2 calls
    assert batch_1.ai_calls_made == 2
    assert batch_1.ai_calls_reused == 1
    assert len(fake_ai.requests) == 2
    assert len(batch_1.issued_tokens) == 3

    # Verify zero PII in AI request and recycled SRS item included
    for req in fake_ai.requests:
        serialized = req.model_dump_json()
        assert "Leo" not in serialized
        assert "Mia" not in serialized
        assert "Hugo" not in serialized
        assert "@getidiomas.test" not in serialized
        assert [i.code for i in req.srs_review_items] == ["GET3-U1-VOCAB-DAYS"]

    # Verify BE-14 recorded exactly 2 usage rows (one per real AI call)
    usage_rows = (await db_session.execute(select(TokenUsageRecord))).scalars().all()
    assert len(usage_rows) == 2
    assert all(r.operation_type == "homework_pack_generation" for r in usage_rows)

    # Run 2 (idempotency): 0 new tokens, 0 new packs, 0 new AI calls
    batch_2 = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=fake_ai,
    )
    assert batch_2.status == "completed"
    assert batch_2.tokens_created == 0
    assert batch_2.tokens_reused == 3
    assert batch_2.packs_created == 0
    assert batch_2.packs_skipped_existing == 3
    assert batch_2.ai_calls_made == 0
    assert len(fake_ai.requests) == 2

    # Inactive student has neither token nor pack
    inactive_student = students[3]
    packs = (await db_session.execute(select(HomeworkPack))).scalars().all()
    tokens = (await db_session.execute(select(WeeklyAccessToken))).scalars().all()
    assert len(packs) == 3
    assert len(tokens) == 3
    assert all(p.student_id != inactive_student.id for p in packs)
    assert all(t.student_id != inactive_student.id for t in tokens)


@pytest.mark.asyncio
async def test_personalized_srs_bypasses_band_cache_and_failures_record_safely(
    db_session: AsyncSession,
) -> None:
    """Students with custom SRS items get personalized AI calls; errors mark FAILED."""
    _, log, items, students = await _seed_published_course(db_session)
    s_core_1, s_core_2 = students[0], students[1]
    custom_srs_item = items[2]

    # Personalized SRS for s_core_2 -> core students no longer share cache key
    fake_ai = FakeAIClient()
    batch = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log.id,
        ai_client=fake_ai,
        srs_items_by_student={s_core_2.id: [custom_srs_item]},
    )
    assert batch.ai_calls_made == 3
    assert batch.ai_calls_reused == 0
    assert batch.packs_created == 3
    assert isinstance(
        HomeworkTokenUsage.model_validate(
            (
                await db_session.execute(
                    select(HomeworkPack).where(HomeworkPack.student_id == s_core_1.id)
                )
            )
            .scalar_one()
            .token_usage_json
        ),
        HomeworkTokenUsage,
    )

    # Fresh log with failing AI client marks packs FAILED without losing tokens
    log2 = WeeklyClassLog(
        course_id=log.course_id,
        teacher_id=log.teacher_id,
        week_start_date=date(2026, 10, 12),
        status=WeeklyLogStatus.PUBLISHED,
        published_at=datetime.now(UTC),
    )
    db_session.add(log2)
    await db_session.flush()
    db_session.add(WeeklyLogItem(weekly_log_id=log2.id, curriculum_item_id=items[1].id))
    await db_session.commit()

    failing_ai = FakeAIClient(fail=True)
    failed_batch = await HomeworkPackGenerationService.generate_initial_weekly_packs(
        db_session,
        weekly_log_id=log2.id,
        ai_client=failing_ai,
    )
    assert failed_batch.status == "failed"
    assert failed_batch.tokens_created == 3
    assert failed_batch.packs_failed == 3
    assert failed_batch.packs_created == 0


def test_compute_day_index_for_date_clamps_monday_to_friday() -> None:
    """Verify day_index maps Mon..Fri to 1..5 and clamps weekends/prior dates."""
    monday = date(2026, 10, 5)
    assert compute_day_index_for_date(monday, date(2026, 10, 4)) == 1
    assert compute_day_index_for_date(monday, date(2026, 10, 5)) == 1
    assert compute_day_index_for_date(monday, date(2026, 10, 7)) == 3
    assert compute_day_index_for_date(monday, date(2026, 10, 9)) == 5
    assert compute_day_index_for_date(monday, date(2026, 10, 11)) == 5
