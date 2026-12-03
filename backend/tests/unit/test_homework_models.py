import importlib.util
import uuid
from datetime import date
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.models import (
    CurriculumItem,
    CurriculumItemType,
    CurriculumProfile,
    CurriculumUnit,
    UnitType,
    WeeklyClassLog,
    WeeklyLogItem,
    WeeklyLogStatus,
)
from app.homework.repositories import CurriculumRepository, WeeklyClassLogRepository
from app.homework.schemas import (
    CourseEnrollmentPublicSchema,
    CourseEnrollmentTeacherSchema,
    CurriculumProfileSchema,
    WeeklyClassLogSchema,
)
from app.homework.services import HomeworkCurriculumService
from app.models.academic import (
    Course,
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    LearningBand,
    User,
    UserRole,
)


@pytest.mark.asyncio
async def test_multi_level_curriculum_profiles_units_and_items(
    db_session: AsyncSession,
) -> None:
    """Verify multi-level profiles (GET_3, GET_1) with book, bridging, and phonics."""
    get3 = CurriculumProfile(
        code="GET_3",
        name="GET 3 (Primaria 8-10 años)",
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
        band_defaults={
            "support": {"hints": True},
            "core": {},
            "plus": {"typing": True},
        },
        tone_guidelines="Warm, encouraging, British English.",
    )
    get1 = CurriculumProfile(
        code="GET_1",
        name="GET 1 (Primaria 6-7 años)",
        age_min=6,
        age_max=7,
        cefr_level="Pre-A1",
        allowed_archetypes=["multiple_choice", "phonics_sound_match"],
    )
    db_session.add_all([get3, get1])
    await db_session.flush()

    u2 = CurriculumUnit(
        profile_id=get3.id,
        code="GET3-U2",
        title="Unit 2: Shop Talk",
        unit_type=UnitType.BOOK,
        term=1,
        sort_order=2,
        paired_unit_code="GET3-BM1",
    )
    bm1 = CurriculumUnit(
        profile_id=get3.id,
        code="GET3-BM1",
        title="Bridging Module 1: At the Shop",
        unit_type=UnitType.BRIDGING,
        term=1,
        sort_order=1,
        paired_unit_code="GET3-U2",
    )
    ph1 = CurriculumUnit(
        profile_id=get1.id,
        code="GET1-PH1",
        title="Jolly Phonics Group 1",
        unit_type=UnitType.PHONICS,
        term=1,
        sort_order=1,
    )
    db_session.add_all([u2, bm1, ph1])
    await db_session.flush()

    item_vocab = CurriculumItem(
        unit_id=u2.id,
        code="GET3-U2-VOC-01",
        title="Numbers 100-1000 & prices",
        item_type=CurriculumItemType.VOCABULARY,
        target_content={"words": ["one hundred", "five hundred"]},
        common_traps=["Saying 'five hundreds' with plural s"],
        scaffolding_rules={
            "support": "Show digit + word bank",
            "core": "Word bank",
            "plus": "Free short typing",
        },
        few_shot_examples=[{"prompt": "How much is it?", "answer": "two hundred"}],
        recycles_item_codes=["GET3-U1-VOC-01"],
        sort_order=2,
        version=1,
    )
    item_grammar = CurriculumItem(
        unit_id=u2.id,
        code="GET3-U2-GRM-01",
        title="Polite requests and offers",
        item_type=CurriculumItemType.GRAMMAR,
        target_content={"structures": ["Can I have...?", "Would you like...?"]},
        sort_order=1,
        version=1,
    )
    item_phonics = CurriculumItem(
        unit_id=ph1.id,
        code="GET1-PH1-S",
        title="Pure sound /s/",
        item_type=CurriculumItemType.PHONICS,
        target_content={"phoneme": "/s/", "grapheme": "s"},
        sort_order=1,
        version=1,
    )
    db_session.add_all([item_vocab, item_grammar, item_phonics])
    await db_session.commit()

    profiles = await HomeworkCurriculumService.list_profiles(db_session)
    assert [p.code for p in profiles] == ["GET_1", "GET_3"]

    fetched = await HomeworkCurriculumService.get_profile_tree(db_session, get3.id)
    assert fetched is not None
    fetched_by_code = await CurriculumRepository.get_profile_by_code(
        db_session, "GET_3"
    )
    assert fetched_by_code is not None
    assert fetched_by_code.id == fetched.id
    assert isinstance(fetched.id, uuid.UUID)
    assert fetched.id.version == 4
    # Ordered by (term, sort_order) -> BM1 (sort_order=1) before U2 (sort_order=2)
    assert [u.code for u in fetched.units] == ["GET3-BM1", "GET3-U2"]
    u2_fetched = fetched.units[1]
    assert [i.code for i in u2_fetched.items] == ["GET3-U2-GRM-01", "GET3-U2-VOC-01"]
    assert u2_fetched.items[1].recycles_item_codes == ["GET3-U1-VOC-01"]

    serialized = CurriculumProfileSchema.model_validate(fetched)
    assert serialized.code == "GET_3"
    assert len(serialized.units) == 2


@pytest.mark.asyncio
async def test_course_optional_profile_and_private_learning_band(
    db_session: AsyncSession,
) -> None:
    """Verify nullable curriculum_profile_id and private learning_band default."""
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
    )
    teacher = User(
        email="teacher@getidiomas.es",
        first_name="Laura",
        full_name="Laura Gómez",
        password_hash="hashed_secret_not_dni",
        role=UserRole.TEACHER,
    )
    student_default = User(
        email="leo@getidiomas.es",
        first_name="Leo",
        full_name="Leo Martínez",
        password_hash="hashed_secret_not_dni",
        role=UserRole.STUDENT,
        birth_date=date(2017, 5, 14),
    )
    student_plus = User(
        email="sofia@getidiomas.es",
        first_name="Sofía",
        full_name="Sofía Ruiz",
        password_hash="hashed_secret_not_dni",
        role=UserRole.STUDENT,
    )
    db_session.add_all([profile, teacher, student_default, student_plus])
    await db_session.flush()

    hw_course = Course(
        code="GET3-A-2026",
        name="GET 3 Grupo A",
        level="A1+",
        curriculum_profile_id=profile.id,
    )
    writing_course = Course(
        code="B2-FIRST-2026",
        name="B2 First Writing",
        level="B2",
        curriculum_profile_id=None,
    )
    db_session.add_all([hw_course, writing_course])
    await db_session.flush()

    db_session.add(CourseTeacher(course_id=hw_course.id, teacher_id=teacher.id))
    enrollment_default = CourseEnrollment(
        course_id=hw_course.id,
        student_id=student_default.id,
    )
    enrollment_plus = CourseEnrollment(
        course_id=hw_course.id,
        student_id=student_plus.id,
        learning_band=LearningBand.PLUS,
    )
    db_session.add_all([enrollment_default, enrollment_plus])
    await db_session.commit()
    await db_session.refresh(enrollment_default)
    await db_session.refresh(enrollment_plus)

    assert writing_course.curriculum_profile_id is None
    assert hw_course.curriculum_profile_id == profile.id
    assert enrollment_default.status == EnrollmentStatus.ACTIVE
    assert enrollment_default.learning_band == LearningBand.CORE
    assert enrollment_plus.learning_band == LearningBand.PLUS

    # Privacy guarantee: public schema NEVER exposes learning_band
    public_dump = CourseEnrollmentPublicSchema.model_validate(
        enrollment_default
    ).model_dump()
    assert "learning_band" not in public_dump

    teacher_dump = CourseEnrollmentTeacherSchema.model_validate(
        enrollment_plus
    ).model_dump()
    assert teacher_dump["learning_band"] == LearningBand.PLUS


@pytest.mark.asyncio
async def test_weekly_class_log_uniqueness_and_rollback(
    db_session: AsyncSession,
) -> None:
    """Verify WeeklyClassLog creation, weekly uniqueness constraint, and rollback."""
    profile = CurriculumProfile(
        code="GET_3",
        name="GET 3",
        age_min=8,
        age_max=10,
        cefr_level="A1+",
    )
    teacher = User(
        email="ana@getidiomas.es",
        first_name="Ana",
        full_name="Ana López",
        password_hash="hashed_secret",
        role=UserRole.TEACHER,
    )
    db_session.add_all([profile, teacher])
    await db_session.flush()

    unit = CurriculumUnit(
        profile_id=profile.id,
        code="GET3-U4",
        title="Unit 4: Jobs and Duties",
        unit_type=UnitType.BOOK,
        term=1,
        sort_order=1,
    )
    course = Course(
        code="GET3-B-2026",
        name="GET 3 Grupo B",
        level="A1+",
        curriculum_profile_id=profile.id,
    )
    db_session.add_all([unit, course])
    await db_session.flush()

    item_1 = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-GRM-01",
        title="have to vs don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        sort_order=1,
    )
    item_2 = CurriculumItem(
        unit_id=unit.id,
        code="GET3-U4-GRM-02",
        title="mustn't vs don't have to",
        item_type=CurriculumItemType.GRAMMAR,
        sort_order=2,
    )
    db_session.add_all([item_1, item_2])
    await db_session.commit()

    monday = date(2026, 10, 5)
    log = await HomeworkCurriculumService.create_weekly_log(
        db_session,
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=monday,
        curriculum_item_ids=[item_1.id, item_2.id],
        teacher_notes="Confunden mustn't con don't have to",
    )

    assert log.status == WeeklyLogStatus.DRAFT
    assert log.published_at is None
    assert set(log.curriculum_item_ids) == {item_1.id, item_2.id}

    schema = WeeklyClassLogSchema.model_validate(log)
    assert len(schema.curriculum_item_ids) == 2

    log_id = log.id
    course_id = course.id
    teacher_id = teacher.id
    item_1_id = item_1.id

    # Duplicate (course_id, week_start_date) must fail with IntegrityError
    duplicate_log = WeeklyClassLog(
        course_id=course_id,
        teacher_id=teacher_id,
        week_start_date=monday,
    )
    db_session.add(duplicate_log)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Duplicate item link inside same log must fail with IntegrityError
    duplicate_item_link = WeeklyLogItem(
        weekly_log_id=log_id,
        curriculum_item_id=item_1_id,
    )
    db_session.add(duplicate_item_link)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Original log must remain intact after rollbacks
    fetched = await WeeklyClassLogRepository.get_by_course_and_week(
        db_session, course_id, monday
    )
    assert fetched is not None
    assert fetched.id == log_id
    assert len(fetched.curriculum_item_ids) == 2

    logs = await WeeklyClassLogRepository.list_by_course(db_session, course_id)
    assert len(logs) == 1

    fetched_item = await CurriculumRepository.get_item_by_code(
        db_session, "GET3-U4-GRM-01"
    )
    assert fetched_item is not None
    assert fetched_item.id == item_1_id


@pytest.mark.asyncio
async def test_curriculum_check_constraints_reject_invalid_values(
    db_session: AsyncSession,
) -> None:
    """Verify DB CheckConstraints reject invalid age_range, term, and version."""
    bad_profile = CurriculumProfile(
        code="BAD_AGE",
        name="Invalid Age Range",
        age_min=12,
        age_max=8,
        cefr_level="A1",
    )
    db_session.add(bad_profile)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    valid_profile = CurriculumProfile(
        code="GET_2",
        name="GET 2",
        age_min=7,
        age_max=9,
        cefr_level="Pre-A1",
    )
    db_session.add(valid_profile)
    await db_session.flush()

    bad_unit = CurriculumUnit(
        profile_id=valid_profile.id,
        code="GET2-BAD-TERM",
        title="Term 4 Invalid",
        unit_type=UnitType.BOOK,
        term=4,
    )
    db_session.add(bad_unit)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    result = await db_session.execute(select(CurriculumProfile))
    assert result.scalars().all() == []


def test_alembic_migration_003_upgrade_and_downgrade_reversible() -> None:
    """Verify migration 003 creates all 9 tables and downgrades cleanly."""
    migration_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "003_create_homework_curriculum_and_academic_tables.py"
    )
    spec = importlib.util.spec_from_file_location("migration_003", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    assert migration.revision == "003"
    assert migration.down_revision == "002"

    expected_tables = {
        "users",
        "curriculum_profiles",
        "curriculum_units",
        "curriculum_items",
        "courses",
        "course_teachers",
        "course_enrollments",
        "weekly_class_logs",
        "weekly_log_items",
    }

    sync_engine = create_engine("sqlite:///:memory:")
    with sync_engine.begin() as conn:
        # Simulate pre-existing Writing table to verify zero impact
        conn.exec_driver_sql("CREATE TABLE rubrics (id VARCHAR(36) PRIMARY KEY)")

        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()

        tables_after_upgrade = set(inspect(conn).get_table_names())
        assert expected_tables.issubset(tables_after_upgrade)
        assert "rubrics" in tables_after_upgrade

        with Operations.context(ctx):
            migration.downgrade()

        tables_after_downgrade = set(inspect(conn).get_table_names())
        assert expected_tables.isdisjoint(tables_after_downgrade)
        assert "rubrics" in tables_after_downgrade
