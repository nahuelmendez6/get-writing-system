"""Unit tests for HW-DATA-01: seed schema, GET 3 dataset, and idempotent loader."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    CurriculumUnit,
    UnitType,
)
from app.homework.repositories import CurriculumRepository, WeeklyClassLogRepository
from app.homework.seeds import (
    AllowedArchetype,
    CurriculumSeedSchema,
    load_curriculum_seed,
    parse_seed_file,
)
from app.homework.seeds.loader import main, run_cli_async
from app.models.academic import Course, User, UserRole
from tests.conftest import TestAsyncSessionLocal

BACKEND_ROOT = Path(__file__).resolve().parents[2]
GET3_SEED_PATH = BACKEND_ROOT / "app" / "homework" / "seeds" / "get3_curriculum.json"


def _minimal_valid_payload() -> dict[str, Any]:
    """Return a minimal valid multi-level curriculum seed payload for mutation tests."""
    return {
        "schema_version": "1.0",
        "profile": {
            "code": "GET_1",
            "name": "GET 1 (Jolly Phonics Starter)",
            "age_min": 6,
            "age_max": 7,
            "cefr_level": "Pre-A1",
            "session_minutes_target": 8,
            "exercises_per_daily_pack": 6,
            "exercises_per_friday_quiz": 8,
            "allowed_archetypes": ["multiple_choice", "phonics_sound_match"],
            "band_defaults": {
                "support": {"hints": True},
                "core": {},
                "plus": {"stretch": True},
            },
            "tone_guidelines": "Playful, warm British English for 6-7 year olds.",
        },
        "units": [
            {
                "code": "GET1-PH1",
                "title": "Jolly Phonics Group 1",
                "unit_type": "phonics",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": "GET1-U1",
                "items": [
                    {
                        "code": "GET1-PH1-SATPIN",
                        "title": "Sounds s, a, t, p, i, n",
                        "item_type": "phonics",
                        "target_content": {"phonemes": ["s", "a", "t", "p", "i", "n"]},
                        "common_traps": ["Adding /e/ before initial /s/ (esnake)."],
                        "scaffolding_rules": {
                            "support": "Show mouth-shape cue + 2 options.",
                            "core": "Audio match with 3 options.",
                            "plus": "Blend CVC words (sat, pin, tap).",
                        },
                        "few_shot_examples": [],
                        "recycles_item_codes": [],
                        "sort_order": 1,
                    }
                ],
            },
            {
                "code": "GET1-U1",
                "title": "Unit 1: Hello Friends",
                "unit_type": "book",
                "term": 1,
                "sort_order": 2,
                "paired_unit_code": "GET1-PH1",
                "items": [
                    {
                        "code": "GET1-U1-GREETINGS",
                        "title": "Basic classroom greetings",
                        "item_type": "vocabulary",
                        "target_content": {"phrases": ["Hello!", "How are you?"]},
                        "common_traps": [],
                        "scaffolding_rules": {"support": "Model first."},
                        "few_shot_examples": [],
                        "recycles_item_codes": ["GET1-PH1-SATPIN"],
                        "sort_order": 1,
                    }
                ],
            },
        ],
    }


def test_schema_accepts_multi_level_phonics_seed() -> None:
    """CurriculumSeedSchema supports non-GET3 levels including phonics units."""
    seed = CurriculumSeedSchema.model_validate(_minimal_valid_payload())
    assert seed.profile.code == "GET_1"
    assert seed.units[0].unit_type == UnitType.PHONICS
    assert AllowedArchetype.PHONICS_SOUND_MATCH in seed.profile.allowed_archetypes


def test_schema_rejects_unknown_paired_unit_code() -> None:
    """Scenario 1: unknown paired_unit_code raises ValidationError naming the code."""
    payload = _minimal_valid_payload()
    payload["units"][0]["paired_unit_code"] = "GET1-DOES-NOT-EXIST"

    with pytest.raises(ValidationError) as exc_info:
        CurriculumSeedSchema.model_validate(payload)
    assert "GET1-DOES-NOT-EXIST" in str(exc_info.value)


def test_schema_rejects_self_paired_unit_code() -> None:
    """A unit cannot pair with itself."""
    payload = _minimal_valid_payload()
    payload["units"][0]["paired_unit_code"] = "GET1-PH1"

    with pytest.raises(ValidationError) as exc_info:
        CurriculumSeedSchema.model_validate(payload)
    assert "GET1-PH1" in str(exc_info.value)


def test_schema_rejects_unknown_and_self_recycled_item_codes() -> None:
    """Scenario 1: unknown or self-referencing recycles_item_codes are rejected."""
    payload_unknown = _minimal_valid_payload()
    payload_unknown["units"][1]["items"][0]["recycles_item_codes"] = ["GET1-GHOST-ITEM"]

    with pytest.raises(ValidationError) as exc_info:
        CurriculumSeedSchema.model_validate(payload_unknown)
    assert "GET1-GHOST-ITEM" in str(exc_info.value)

    payload_self = _minimal_valid_payload()
    payload_self["units"][0]["items"][0]["recycles_item_codes"] = ["GET1-PH1-SATPIN"]

    with pytest.raises(ValidationError) as exc_info_self:
        CurriculumSeedSchema.model_validate(payload_self)
    assert "GET1-PH1-SATPIN" in str(exc_info_self.value)


def test_schema_rejects_duplicate_unit_or_item_codes() -> None:
    """Duplicate unit codes or item codes within the same JSON seed are rejected."""
    payload_dup_unit = _minimal_valid_payload()
    payload_dup_unit["units"][1]["code"] = "GET1-PH1"
    payload_dup_unit["units"][0]["paired_unit_code"] = None
    payload_dup_unit["units"][1]["paired_unit_code"] = None

    with pytest.raises(ValidationError) as exc_unit:
        CurriculumSeedSchema.model_validate(payload_dup_unit)
    assert "Duplicate unit code" in str(exc_unit.value)

    payload_dup_item = _minimal_valid_payload()
    payload_dup_item["units"][1]["items"][0]["code"] = "GET1-PH1-SATPIN"
    payload_dup_item["units"][1]["items"][0]["recycles_item_codes"] = []

    with pytest.raises(ValidationError) as exc_item:
        CurriculumSeedSchema.model_validate(payload_dup_item)
    assert "Duplicate curriculum item code" in str(exc_item.value)


def test_schema_rejects_free_chat_archetype_and_invalid_bands() -> None:
    """Closed archetype and valid learning band constraints are strictly enforced."""
    payload_arch = _minimal_valid_payload()
    payload_arch["profile"]["allowed_archetypes"].append("free_chat")
    with pytest.raises(ValidationError):
        CurriculumSeedSchema.model_validate(payload_arch)

    payload_band = _minimal_valid_payload()
    payload_band["units"][0]["items"][0]["scaffolding_rules"]["advanced"] = "nope"
    with pytest.raises(ValidationError) as exc_band:
        CurriculumSeedSchema.model_validate(payload_band)
    assert "advanced" in str(exc_band.value)

    payload_age = _minimal_valid_payload()
    payload_age["profile"]["age_min"] = 10
    payload_age["profile"]["age_max"] = 8
    with pytest.raises(ValidationError):
        CurriculumSeedSchema.model_validate(payload_age)

    payload_dup_arch = _minimal_valid_payload()
    payload_dup_arch["profile"]["allowed_archetypes"] = [
        "multiple_choice",
        "multiple_choice",
    ]
    with pytest.raises(ValidationError):
        CurriculumSeedSchema.model_validate(payload_dup_arch)

    payload_bad_band_default = _minimal_valid_payload()
    payload_bad_band_default["profile"]["band_defaults"]["expert"] = {}
    with pytest.raises(ValidationError):
        CurriculumSeedSchema.model_validate(payload_bad_band_default)

    payload_dup_recycle = _minimal_valid_payload()
    payload_dup_recycle["units"][1]["items"][0]["recycles_item_codes"] = [
        "GET1-PH1-SATPIN",
        "GET1-PH1-SATPIN",
    ]
    with pytest.raises(ValidationError):
        CurriculumSeedSchema.model_validate(payload_dup_recycle)


def test_get3_seed_file_valid_and_zero_pii() -> None:
    """GET 3 dataset parses strictly, covers all required units, and has zero PII."""
    seed = parse_seed_file(GET3_SEED_PATH)
    assert seed.profile.code == "GET_3"
    assert AllowedArchetype.PHONICS_SOUND_MATCH not in seed.profile.allowed_archetypes
    assert len(seed.profile.allowed_archetypes) == 6

    unit_codes = {unit.code for unit in seed.units}
    required_codes = {
        "GET3-U1",
        "GET3-U5",
        "GET3-U2",
        "GET3-U4",
        "GET3-BM1",
        "GET3-BM2",
        "GET3-BM3",
        "GET3-BM4",
        "GET3-U3",
        "GET3-U6",
        "GET3-U7",
        "GET3-U8",
    }
    assert required_codes.issubset(unit_codes)

    raw_text = GET3_SEED_PATH.read_text(encoding="utf-8")
    forbidden_pii_names = [
        "ekain",
        "erik",
        "zoe",
        "amane",
        "unax",
        "luca",
        "ara",
        "aisha",
        "joao",
        "enzo",
        "ane",
        "iker",
        "sophie",
        "marcela",
    ]
    for name in forbidden_pii_names:
        assert not re.search(rf"\b{name}\b", raw_text, flags=re.IGNORECASE), (
            f"Unexpected PII token found in get3_curriculum.json: {name}"
        )


@pytest.mark.asyncio
async def test_load_get3_seed_clean_database(db_session: AsyncSession) -> None:
    """Scenario 2: clean DB load creates GET_3 profile, 12 units, and all items v1."""
    seed = parse_seed_file(GET3_SEED_PATH)
    expected_units = len(seed.units)
    expected_items = sum(len(unit.items) for unit in seed.units)

    report = await load_curriculum_seed(db_session, seed)
    await db_session.commit()

    assert report.profile_code == "GET_3"
    assert report.profile_action == "created"
    assert report.units_created == expected_units
    assert report.units_updated == 0
    assert report.units_unchanged == 0
    assert report.items_created == expected_items
    assert report.items_updated == 0
    assert report.items_unchanged == 0

    profile = await CurriculumRepository.get_profile_by_code(db_session, "GET_3")
    assert profile is not None
    assert len(profile.units) == expected_units

    all_items = [item for unit in profile.units for item in unit.items]
    assert len(all_items) == expected_items
    assert all(item.version == 1 for item in all_items)


@pytest.mark.asyncio
async def test_idempotent_reload_selective_versioning_and_weekly_log_safety(
    db_session: AsyncSession,
) -> None:
    """Scenario 3: repeat load is a no-op; edits bump version and keep UUID + logs."""
    seed = parse_seed_file(GET3_SEED_PATH)
    expected_units = len(seed.units)
    expected_items = sum(len(unit.items) for unit in seed.units)

    await load_curriculum_seed(db_session, seed)
    await db_session.commit()

    profile = await CurriculumRepository.get_profile_by_code(db_session, "GET_3")
    assert profile is not None

    item_a = await CurriculumRepository.get_item_by_code(
        db_session, "GET3-BM2-MUSTNT-VS-DONT-HAVE-TO"
    )
    item_b = await CurriculumRepository.get_item_by_code(
        db_session, "GET3-BM1-BIG-NUMBERS"
    )
    assert item_a is not None
    assert item_b is not None
    original_uuid_a = item_a.id
    original_uuid_b = item_b.id

    teacher = User(
        email="teacher.get3@example.com",
        first_name="GET3",
        full_name="GET3 Teacher",
        password_hash="hashed-password",
        role=UserRole.TEACHER,
    )
    db_session.add(teacher)
    await db_session.flush()

    course = Course(
        code="GET3-PILOT-MON",
        name="GET 3 Pilot Group",
        level="A1+",
        academic_period="2026-2027",
        curriculum_profile_id=profile.id,
    )
    db_session.add(course)
    await db_session.flush()

    weekly_log = await WeeklyClassLogRepository.create_log(
        db_session,
        course_id=course.id,
        teacher_id=teacher.id,
        week_start_date=date(2026, 11, 30),
        curriculum_item_ids=[item_a.id, item_b.id],
        teacher_notes="Focus on mustn't vs don't have to.",
    )
    await db_session.commit()

    # 1) Re-run with identical payload -> strictly unchanged
    second_report = await load_curriculum_seed(db_session, seed)
    await db_session.commit()

    assert second_report.profile_action == "unchanged"
    assert second_report.units_created == 0
    assert second_report.units_updated == 0
    assert second_report.units_unchanged == expected_units
    assert second_report.items_created == 0
    assert second_report.items_updated == 0
    assert second_report.items_unchanged == expected_items

    total_profiles = await db_session.scalar(select(func.count(CurriculumProfile.id)))
    total_units = await db_session.scalar(select(func.count(CurriculumUnit.id)))
    total_items = await db_session.scalar(select(func.count(CurriculumItem.id)))
    assert total_profiles == 1
    assert total_units == expected_units
    assert total_items == expected_items

    # 2) Modify common_traps on one referenced item only
    mutated_raw = json.loads(GET3_SEED_PATH.read_text(encoding="utf-8"))
    for unit_dict in mutated_raw["units"]:
        for item_dict in unit_dict["items"]:
            if item_dict["code"] == "GET3-BM2-MUSTNT-VS-DONT-HAVE-TO":
                item_dict["common_traps"].append(
                    "Forgetting the test question 'Can I do it if I want?'."
                )
            elif item_dict["code"] == "GET3-BM1-BIG-NUMBERS":
                # Re-order dict keys only — semantic content is unchanged
                item_dict["scaffolding_rules"] = dict(
                    reversed(list(item_dict["scaffolding_rules"].items()))
                )

    mutated_seed = CurriculumSeedSchema.model_validate(mutated_raw)
    third_report = await load_curriculum_seed(db_session, mutated_seed)
    await db_session.commit()

    assert third_report.profile_action == "unchanged"
    assert third_report.units_updated == 0
    assert third_report.items_updated == 1
    assert third_report.items_unchanged == expected_items - 1

    refreshed_a = await CurriculumRepository.get_item_by_code(
        db_session, "GET3-BM2-MUSTNT-VS-DONT-HAVE-TO"
    )
    refreshed_b = await CurriculumRepository.get_item_by_code(
        db_session, "GET3-BM1-BIG-NUMBERS"
    )
    assert refreshed_a is not None and refreshed_b is not None
    assert refreshed_a.id == original_uuid_a
    assert refreshed_a.version == 2
    assert refreshed_b.id == original_uuid_b
    assert refreshed_b.version == 1

    # WeeklyClassLog references remain completely intact
    fetched_log = await WeeklyClassLogRepository.get_by_course_and_week(
        db_session, course.id, date(2026, 11, 30)
    )
    assert fetched_log is not None
    assert fetched_log.id == weekly_log.id
    assert set(fetched_log.curriculum_item_ids) == {original_uuid_a, original_uuid_b}

    # 3) Updating profile and unit metadata updates cleanly without deleting items
    profile_unit_mutated = copy.deepcopy(mutated_raw)
    profile_unit_mutated["profile"]["session_minutes_target"] = 12
    profile_unit_mutated["units"][0]["title"] = "Unit 1: New School (Updated)"
    fourth_report = await load_curriculum_seed(
        db_session, CurriculumSeedSchema.model_validate(profile_unit_mutated)
    )
    await db_session.commit()
    assert fourth_report.profile_action == "updated"
    assert fourth_report.units_updated == 1
    assert fourth_report.items_updated == 0

    # 4) Partial seed omitting existing items NEVER deletes historical items
    partial_raw = copy.deepcopy(profile_unit_mutated)
    partial_raw["units"] = [
        unit for unit in partial_raw["units"] if unit["code"] == "GET3-U1"
    ]
    partial_seed = CurriculumSeedSchema.model_validate(partial_raw)
    await load_curriculum_seed(db_session, partial_seed)
    await db_session.commit()

    still_total_items = await db_session.scalar(select(func.count(CurriculumItem.id)))
    assert still_total_items == expected_items


@pytest.mark.asyncio
async def test_cli_dry_run_real_load_and_errors(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    """Scenario 4: --dry-run validates without DB writes; invalid inputs fail."""
    # Dry-run writes nothing to DB
    code_dry, msg_dry = await run_cli_async(
        GET3_SEED_PATH,
        dry_run=True,
        session_factory=TestAsyncSessionLocal,
    )
    assert code_dry == 0
    assert "DRY-RUN OK" in msg_dry
    assert (await db_session.scalar(select(func.count(CurriculumProfile.id)))) == 0

    # Real CLI load commits into DB
    code_load, msg_load = await run_cli_async(
        GET3_SEED_PATH,
        dry_run=False,
        session_factory=TestAsyncSessionLocal,
    )
    assert code_load == 0
    assert "SEED LOADED" in msg_load
    assert (await db_session.scalar(select(func.count(CurriculumProfile.id)))) == 1

    # Missing file
    code_missing, msg_missing = await run_cli_async(
        tmp_path / "missing.json", dry_run=True
    )
    assert code_missing == 1
    assert "not found" in msg_missing.lower()

    # Malformed JSON
    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    code_json, msg_json = await run_cli_async(bad_json, dry_run=True)
    assert code_json == 1
    assert "invalid json" in msg_json.lower()

    # Schema validation error
    invalid_schema_file = tmp_path / "invalid_schema.json"
    bad_payload = _minimal_valid_payload()
    bad_payload["units"][0]["paired_unit_code"] = "UNKNOWN-UNIT"
    invalid_schema_file.write_text(json.dumps(bad_payload), encoding="utf-8")
    code_schema, msg_schema = await run_cli_async(invalid_schema_file, dry_run=True)
    assert code_schema == 1
    assert "UNKNOWN-UNIT" in msg_schema

    # Empty file and directory path errors
    empty_file = tmp_path / "empty.json"
    empty_file.write_text("", encoding="utf-8")
    code_empty, msg_empty = await run_cli_async(empty_file, dry_run=True)
    assert code_empty == 1
    assert "empty" in msg_empty.lower()

    code_dir, msg_dir = await run_cli_async(tmp_path, dry_run=True)
    assert code_dir == 1
    assert "regular file" in msg_dir.lower()


def test_cli_main_in_process_dry_run_and_error(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Verify `main()` parses CLI args and writes to stdout/stderr properly."""
    assert main(["--file", str(GET3_SEED_PATH), "--dry-run"]) == 0
    captured = capsys.readouterr()
    assert "DRY-RUN OK" in captured.out
    assert captured.err == ""

    assert main(["--file", str(tmp_path / "nope.json"), "--dry-run"]) == 1
    captured_err = capsys.readouterr()
    assert "ERROR:" in captured_err.err


def test_cli_module_invocation_dry_run_subprocess() -> None:
    """Verify `python -m app.homework.seeds.loader --file ... --dry-run` cleanly."""
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.homework.seeds.loader",
            "--file",
            str(GET3_SEED_PATH),
            "--dry-run",
        ],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "DRY-RUN OK" in proc.stdout
    assert "RuntimeWarning" not in proc.stderr
