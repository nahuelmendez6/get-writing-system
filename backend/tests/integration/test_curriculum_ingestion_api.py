"""Integration & CLI tests for Curriculum Ingestion (HW-BE-07 / HW-DATA-02)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token
from app.homework.ai_client import HomeworkAIServiceError
from app.homework.exercise_schemas import HomeworkTokenUsage
from app.homework.ingestion_schemas import (
    CurriculumIngestAIRequest,
    CurriculumIngestAIResponse,
    ExtractedFileSummarySchema,
    ExtractionSummarySchema,
)
from app.homework.ingestion_service import (
    CurriculumIngestionService,
    get_job_temp_dir,
)
from app.homework.models import (
    CurriculumIngestionStatus,
    CurriculumItem,
)
from app.homework.seeds.ingest_cli import build_arg_parser, run_ingest_cli_async
from app.homework.seeds.loader import parse_seed_file
from app.homework.seeds.schema import CurriculumSeedSchema
from app.models.academic import User, UserRole
from app.models.consumption import TokenUsageRecord
from tests.conftest import TestAsyncSessionLocal


class FakeCurriculumIngestAIClient:
    """Deterministic fake AI client mirroring ai_service /curriculum/ingest."""

    def __init__(self, *, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.calls: list[CurriculumIngestAIRequest] = []

    async def ingest_curriculum(
        self,
        request: CurriculumIngestAIRequest,
        *,
        timeout_seconds: float = 120.0,
    ) -> CurriculumIngestAIResponse:
        self.calls.append(request)
        if self.should_fail:
            raise HomeworkAIServiceError(
                "Simulated AI provider outage", status_code=502, retryable=True
            )

        prefix = request.profile.code.replace("_", "")
        if request.existing_curriculum_json:
            # Update mode: preserve existing codes and enrich first item + add new item
            raw_seed = json.loads(json.dumps(request.existing_curriculum_json))
            raw_seed["profile"] = request.profile.model_dump(mode="json")
            first_unit = raw_seed["units"][0]
            first_unit["items"][0]["title"] = (
                f"{first_unit['items'][0]['title']} (Updated)"
            )
            first_unit["items"].append(
                {
                    "code": f"{first_unit['code']}-EXTRA1",
                    "title": "New Enriched Vocabulary Item",
                    "item_type": "vocabulary",
                    "target_content": {"vocabulary": ["biscuits", "rubber"]},
                    "common_traps": ["British English spelling"],
                    "scaffolding_rules": {
                        "support": "Word bank",
                        "core": "Multiple choice",
                        "plus": "Recall",
                    },
                    "few_shot_examples": [{"archetype": "multiple_choice"}],
                    "recycles_item_codes": [first_unit["items"][0]["code"]],
                    "sort_order": len(first_unit["items"]) + 1,
                }
            )
            seed = CurriculumSeedSchema.model_validate(raw_seed)
        else:
            seed = CurriculumSeedSchema.model_validate(
                {
                    "schema_version": "1.0",
                    "profile": request.profile.model_dump(mode="json"),
                    "units": [
                        {
                            "code": f"{prefix}-U1",
                            "title": "Unit 1: Classroom Fun",
                            "unit_type": "book",
                            "term": 1,
                            "sort_order": 1,
                            "paired_unit_code": None,
                            "items": [
                                {
                                    "code": f"{prefix}-U1-V1",
                                    "title": "Classroom Vocabulary",
                                    "item_type": "vocabulary",
                                    "target_content": {
                                        "vocabulary": ["rubber", "ruler", "colour"]
                                    },
                                    "common_traps": ["Avoid 'eraser'"],
                                    "scaffolding_rules": {
                                        "support": "3 options",
                                        "core": "4 options",
                                        "plus": "Short recall",
                                    },
                                    "few_shot_examples": [
                                        {"archetype": "multiple_choice"}
                                    ],
                                    "recycles_item_codes": [],
                                    "sort_order": 1,
                                }
                            ],
                        }
                    ],
                }
            )

        return CurriculumIngestAIResponse(
            seed_json=seed,
            extraction_summary=ExtractionSummarySchema(
                total_files=len(request.documents),
                total_pages=2,
                total_chars=500,
                suspected_scanned_pages={},
                total_pii_redacted=3,
                pii_types=["STUDENT_NAME"],
                files=[
                    ExtractedFileSummarySchema(
                        filename=doc.filename,
                        doc_role=doc.doc_role,
                        size_bytes=120,
                        page_count=2,
                        char_count=500,
                        suspected_scanned_pages=[],
                        pii_redacted_count=3,
                        pii_types=["STUDENT_NAME"],
                    )
                    for doc in request.documents
                ],
            ),
            warnings=["Revisa las páginas de vocabulario de la Unidad 1."],
            model_used="gemini-3-flash-preview",
            prompt_version="curr_ingest_v1.0",
            token_usage=HomeworkTokenUsage(
                input_tokens=450,
                output_tokens=320,
                total_tokens=770,
                estimated_cost_usd=0.000173,
                estimated_cost_eur=0.000159,
            ),
        )


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(user_id=user.id, role=user.role)
    return {"Authorization": f"Bearer {token}"}


def _profile_meta_dict(code: str = "GET_2") -> dict[str, Any]:
    return {
        "code": code,
        "name": "GET 2 (Team Up Now 2 + Pre-A1 Starters)",
        "age_min": 7,
        "age_max": 8,
        "cefr_level": "Pre-A1",
        "session_minutes_target": 10,
        "exercises_per_daily_pack": 7,
        "exercises_per_friday_quiz": 10,
        "allowed_archetypes": [
            "multiple_choice",
            "fill_blank_bank",
            "word_unscramble",
            "phonics_sound_match",
        ],
        "band_defaults": {"support": {}, "core": {}, "plus": {}},
        "tone_guidelines": "British English for young learners.",
    }


@pytest_asyncio.fixture
async def rbac_users(db_session: AsyncSession) -> dict[str, User]:
    admin = User(
        email="admin.ingest@getidiomas.local",
        first_name="Elena",
        full_name="Elena Directora",
        password_hash="hashed",
        role=UserRole.ADMIN,
        is_active=True,
    )
    teacher = User(
        email="teacher.ingest@getidiomas.local",
        first_name="Laura",
        full_name="Laura Docente",
        password_hash="hashed",
        role=UserRole.TEACHER,
        is_active=True,
    )
    student = User(
        email="student.ingest@getidiomas.local",
        first_name="Leo",
        full_name="Leo Alumno",
        password_hash="hashed",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([admin, teacher, student])
    await db_session.commit()
    return {"admin": admin, "teacher": teacher, "student": student}


@pytest.mark.asyncio
async def test_curriculum_ingestion_rbac_allows_admin_and_teacher_blocks_student(
    async_client: AsyncClient,
    rbac_users: dict[str, User],
) -> None:
    fake_id = uuid.uuid4()
    student_headers = _auth_header(rbac_users["student"])
    assert (
        await async_client.get(
            "/api/v1/homework/curriculum/ingest", headers=student_headers
        )
    ).status_code == 403
    assert (
        await async_client.get(
            f"/api/v1/homework/curriculum/ingest/{fake_id}", headers=student_headers
        )
    ).status_code == 403
    assert (
        await async_client.patch(
            f"/api/v1/homework/curriculum/ingest/{fake_id}",
            headers=student_headers,
            json={"draft_json": {}},
        )
    ).status_code == 403
    assert (
        await async_client.post(
            f"/api/v1/homework/curriculum/ingest/{fake_id}/publish",
            headers=student_headers,
        )
    ).status_code == 403
    assert (
        await async_client.post(
            "/api/v1/homework/curriculum/import-json",
            headers=student_headers,
            json={"seed_json": {}, "dry_run": True},
        )
    ).status_code == 403
    assert (
        await async_client.get(
            f"/api/v1/homework/curriculum/profiles/{fake_id}/export-json",
            headers=student_headers,
        )
    ).status_code == 403
    assert (
        await async_client.get(
            f"/api/v1/homework/curriculum/profiles/{fake_id}/editor",
            headers=student_headers,
        )
    ).status_code == 403
    assert (
        await async_client.put(
            f"/api/v1/homework/curriculum/profiles/{fake_id}",
            headers=student_headers,
            json={"seed_json": {}, "delete_removed": True},
        )
    ).status_code == 403
    assert (
        await async_client.post(
            "/api/v1/homework/curriculum/ingest",
            headers=student_headers,
            files={"files": ("u1.txt", b"Unit 1", "text/plain")},
            data={"profile_metadata": json.dumps(_profile_meta_dict())},
        )
    ).status_code == 403

    # TEACHER is allowed to access curriculum ingestion catalog endpoints
    teacher_headers = _auth_header(rbac_users["teacher"])
    assert (
        await async_client.get(
            "/api/v1/homework/curriculum/ingest", headers=teacher_headers
        )
    ).status_code == 200


@pytest.mark.asyncio
async def test_full_ingestion_lifecycle_temp_cleanup_edit_publish_and_export(
    async_client: AsyncClient,
    db_session: AsyncSession,
    rbac_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_headers = _auth_header(rbac_users["admin"])
    fake_ai = FakeCurriculumIngestAIClient()
    monkeypatch.setattr(settings, "CELERY_TASK_ALWAYS_EAGER", True)

    with patch(
        "app.homework.ingestion_service.HomeworkAIServiceClient",
        return_value=fake_ai,
    ):
        resp = await async_client.post(
            "/api/v1/homework/curriculum/ingest",
            headers=admin_headers,
            files=[
                ("files", ("get2_booklet.txt", b"Unit 1: Classroom Fun", "text/plain"))
            ],
            data={
                "profile_metadata": json.dumps(_profile_meta_dict("GET_2")),
                "doc_roles": json.dumps(["booklet"]),
                "additional_instructions": "Focus on British English.",
            },
        )

    assert resp.status_code == 202
    job_data = resp.json()
    job_id = job_data["job_id"]
    assert job_data["status"] == "ready_for_review"
    assert job_data["diff_preview"]["profile_action"] == "created"
    assert job_data["diff_preview"]["units_to_create"] == 1
    assert job_data["diff_preview"]["items_to_create"] == 1

    # Verify temporary staged directory was unconditionally deleted in finally
    assert not get_job_temp_dir(uuid.UUID(job_id)).exists()

    # Verify BE-14 token usage was logged under operation_type="curriculum_ingestion"
    usage_rows = (
        (
            await db_session.execute(
                select(TokenUsageRecord).where(
                    TokenUsageRecord.operation_type == "curriculum_ingestion"
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(usage_rows) == 1
    assert usage_rows[0].total_tokens == 770

    # Edit draft via PATCH
    edited_draft = dict(job_data["draft_json"])
    edited_draft["units"][0]["title"] = "Unit 1: Classroom Fun (Reviewed)"
    patch_resp = await async_client.patch(
        f"/api/v1/homework/curriculum/ingest/{job_id}",
        headers=admin_headers,
        json={"draft_json": edited_draft},
    )
    assert patch_resp.status_code == 200
    assert (
        patch_resp.json()["draft_json"]["units"][0]["title"]
        == "Unit 1: Classroom Fun (Reviewed)"
    )

    # Publish via POST /publish
    pub_resp = await async_client.post(
        f"/api/v1/homework/curriculum/ingest/{job_id}/publish",
        headers=admin_headers,
    )
    assert pub_resp.status_code == 200
    pub_body = pub_resp.json()
    assert pub_body["status"] == "published"
    assert pub_body["load_report"]["profile_code"] == "GET_2"
    assert pub_body["load_report"]["units_created"] == 1
    assert pub_body["load_report"]["items_created"] == 1

    # Verify profile appears in GET /curriculum/profiles and round-trips via export-json
    profiles_resp = await async_client.get(
        "/api/v1/homework/curriculum/profiles", headers=admin_headers
    )
    assert profiles_resp.status_code == 200
    get2_profile = next(p for p in profiles_resp.json() if p["code"] == "GET_2")

    export_resp = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{get2_profile['id']}/export-json",
        headers=admin_headers,
    )
    assert export_resp.status_code == 200
    exported_seed = CurriculumSeedSchema.model_validate(export_resp.json())
    assert exported_seed.profile.code == "GET_2"
    assert exported_seed.units[0].title == "Unit 1: Classroom Fun (Reviewed)"


@pytest.mark.asyncio
async def test_temp_files_cleaned_up_on_ai_failure(
    db_session: AsyncSession,
    rbac_users: dict[str, User],
) -> None:
    failing_ai = FakeCurriculumIngestAIClient(should_fail=True)
    detail = await CurriculumIngestionService.create_ingestion_job(
        db_session,
        current_user=rbac_users["admin"],
        files_payload=[("booklet.txt", b"Unit 1 content", "booklet")],
        profile_meta=CurriculumSeedSchema.model_validate(
            {
                "schema_version": "1.0",
                "profile": _profile_meta_dict("GET_4"),
                "units": [
                    {
                        "code": "GET4-U1",
                        "title": "U1",
                        "unit_type": "book",
                        "term": 1,
                        "sort_order": 1,
                        "items": [
                            {
                                "code": "GET4-U1-V1",
                                "title": "V1",
                                "item_type": "vocabulary",
                                "sort_order": 1,
                            }
                        ],
                    }
                ],
            }
        ).profile,
        ai_client=failing_ai,
    )
    assert detail.status == CurriculumIngestionStatus.FAILED
    assert (
        detail.error_message and "Simulated AI provider outage" in detail.error_message
    )
    # Guaranteed zero-retention temp cleanup even on failure!
    assert not get_job_temp_dir(detail.id).exists()


@pytest.mark.asyncio
async def test_update_mode_preserves_uuids_and_bumps_version_without_deletes(
    async_client: AsyncClient,
    db_session: AsyncSession,
    rbac_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_headers = _auth_header(rbac_users["admin"])
    # Initial seed via import-json
    initial_seed = {
        "schema_version": "1.0",
        "profile": _profile_meta_dict("GET_5"),
        "units": [
            {
                "code": "GET5-U1",
                "title": "Unit 1: Original",
                "unit_type": "book",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": None,
                "items": [
                    {
                        "code": "GET5-U1-V1",
                        "title": "Original Vocab",
                        "item_type": "vocabulary",
                        "target_content": {"vocabulary": ["colour"]},
                        "common_traps": [],
                        "scaffolding_rules": {"support": "a", "core": "b", "plus": "c"},
                        "few_shot_examples": [{"archetype": "multiple_choice"}],
                        "recycles_item_codes": [],
                        "sort_order": 1,
                    }
                ],
            }
        ],
    }

    # Dry-run first
    dry_resp = await async_client.post(
        "/api/v1/homework/curriculum/import-json",
        headers=admin_headers,
        json={"seed_json": initial_seed, "dry_run": True},
    )
    assert dry_resp.status_code == 200
    assert dry_resp.json()["valid"] is True
    assert dry_resp.json()["load_report"] is None
    assert dry_resp.json()["diff_preview"]["units_to_create"] == 1

    # Real import
    real_resp = await async_client.post(
        "/api/v1/homework/curriculum/import-json",
        headers=admin_headers,
        json={"seed_json": initial_seed, "dry_run": False},
    )
    assert real_resp.status_code == 200
    assert real_resp.json()["load_report"]["items_created"] == 1

    orig_item = (
        await db_session.execute(
            select(CurriculumItem).where(CurriculumItem.code == "GET5-U1-V1")
        )
    ).scalar_one()
    orig_uuid = orig_item.id
    assert orig_item.version == 1

    # Run update-mode ingestion job
    fake_ai = FakeCurriculumIngestAIClient()
    monkeypatch.setattr(settings, "CELERY_TASK_ALWAYS_EAGER", True)
    with patch(
        "app.homework.ingestion_service.HomeworkAIServiceClient",
        return_value=fake_ai,
    ):
        up_resp = await async_client.post(
            "/api/v1/homework/curriculum/ingest",
            headers=admin_headers,
            files=[("files", ("new_notes.txt", b"Extra notes", "text/plain"))],
            data={"profile_metadata": json.dumps(_profile_meta_dict("GET_5"))},
        )
    assert up_resp.status_code == 202
    up_job = up_resp.json()
    assert up_job["mode"] == "update"
    assert "GET5-U1-V1" in up_job["existing_item_codes"]

    pub_resp = await async_client.post(
        f"/api/v1/homework/curriculum/ingest/{up_job['job_id']}/publish",
        headers=admin_headers,
    )
    assert pub_resp.status_code == 200
    report = pub_resp.json()["load_report"]
    assert report["items_updated"] == 1
    assert report["items_created"] == 1

    db_session.expire_all()
    updated_item = (
        await db_session.execute(
            select(CurriculumItem).where(CurriculumItem.code == "GET5-U1-V1")
        )
    ).scalar_one()
    assert updated_item.id == orig_uuid
    assert updated_item.version == 2


@pytest.mark.asyncio
async def test_ingest_cli_end_to_end_with_load_and_export(
    tmp_path: Path,
    db_session: AsyncSession,
) -> None:
    _ = db_session
    src_dir = tmp_path / "sources"
    src_dir.mkdir()
    (src_dir / "get2_booklet.txt").write_text(
        "Unit 1: Classroom Objects\nrubber, pencil, ruler\n",
        encoding="utf-8",
    )
    out_file = tmp_path / "get2_curriculum.json"
    export_file = tmp_path / "get2_exported.json"

    parser = build_arg_parser()
    args = parser.parse_args(
        [
            "--source-dir",
            str(src_dir),
            "--code",
            "GET_2",
            "--name",
            "GET 2 (Starters)",
            "--age-min",
            "7",
            "--age-max",
            "8",
            "--cefr",
            "Pre-A1",
            "--out",
            str(out_file),
            "--mock",
            "--load",
        ]
    )

    fake_ai = FakeCurriculumIngestAIClient()
    exit_code, msg = await run_ingest_cli_async(
        args,
        ai_client=fake_ai,
        session_factory=TestAsyncSessionLocal,
    )
    assert exit_code == 0, msg
    assert "INGEST OK" in msg
    assert "DB LOADED" in msg
    assert out_file.exists()
    parsed = parse_seed_file(out_file)
    assert parsed.profile.code == "GET_2"

    # Export back from DB
    export_args = parser.parse_args(
        [
            "--export-profile",
            "GET_2",
            "--out",
            str(export_file),
        ]
    )
    exp_code, exp_msg = await run_ingest_cli_async(
        export_args,
        session_factory=TestAsyncSessionLocal,
    )
    assert exp_code == 0, exp_msg
    assert "EXPORT OK" in exp_msg
    exported = parse_seed_file(export_file)
    assert exported.profile.code == "GET_2"
    assert len(exported.units) == len(parsed.units)


@pytest.mark.asyncio
async def test_course_first_curriculum_ingestion_and_auto_link(
    async_client: AsyncClient,
    rbac_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Create course without profile, ingest materials inside it, and auto-link."""
    monkeypatch.setattr(settings, "CELERY_TASK_ALWAYS_EAGER", True)
    admin_headers = _auth_header(rbac_users["admin"])
    teacher_headers = _auth_header(rbac_users["teacher"])

    # 1. Create a course without curriculum_profile_id
    create_resp = await async_client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "code": "GET2-TUE-1700",
            "name": "GET 2 Martes 17:00",
            "level": "A1",
            "academic_period": "2026-2027",
            "curriculum_profile_id": None,
            "teacher_ids": [str(rbac_users["teacher"].id)],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    course_data = create_resp.json()
    course_id = course_data["id"]
    assert course_data["curriculum_profile_id"] is None

    # Assigned teacher & admin can fetch GET /courses/{course_id}
    detail_admin = await async_client.get(
        f"/api/v1/courses/{course_id}", headers=admin_headers
    )
    assert detail_admin.status_code == 200
    assert detail_admin.json()["code"] == "GET2-TUE-1700"

    detail_teacher = await async_client.get(
        f"/api/v1/courses/{course_id}", headers=teacher_headers
    )
    assert detail_teacher.status_code == 200

    # 2. Upload curriculum documents linked to this course
    fake_ai = FakeCurriculumIngestAIClient()
    with patch(
        "app.homework.ingestion_service.HomeworkAIServiceClient",
        return_value=fake_ai,
    ):
        ingest_resp = await async_client.post(
            "/api/v1/homework/curriculum/ingest",
            headers=admin_headers,
            files=[
                (
                    "files",
                    (
                        "course_booklet.txt",
                        b"Unit 1: Classroom Objects\nrubber, ruler, colour\n",
                        "text/plain",
                    ),
                )
            ],
            data={
                "profile_metadata": json.dumps(_profile_meta_dict("GET_COURSE1")),
                "course_id": course_id,
            },
        )
    assert ingest_resp.status_code == 202, ingest_resp.text
    job = ingest_resp.json()
    assert job["target_course_id"] == course_id
    assert job["status"] == CurriculumIngestionStatus.READY_FOR_REVIEW.value

    # 3. Course-scoped jobs list includes this job
    list_resp = await async_client.get(
        f"/api/v1/homework/curriculum/ingest?course_id={course_id}",
        headers=admin_headers,
    )
    assert list_resp.status_code == 200
    job_ids = [j["id"] for j in list_resp.json()]
    assert job["id"] in job_ids

    # 4. Publish job -> profile is created AND auto-linked to course
    pub_resp = await async_client.post(
        f"/api/v1/homework/curriculum/ingest/{job['id']}/publish",
        headers=admin_headers,
    )
    assert pub_resp.status_code == 200, pub_resp.text
    pub_data = pub_resp.json()
    assert pub_data["assigned_course_id"] == course_id
    assert pub_data["profile_id"] is not None
    profile_id = pub_data["profile_id"]

    # 5. Course detail now reflects the linked profile
    after_pub = await async_client.get(
        f"/api/v1/courses/{course_id}", headers=admin_headers
    )
    assert after_pub.status_code == 200
    assert after_pub.json()["curriculum_profile_id"] == profile_id
    assert after_pub.json()["curriculum_profile_code"] == "GET_COURSE1"

    # 6. Admin can unlink and re-link via PATCH /courses/{course_id}
    unlink_resp = await async_client.patch(
        f"/api/v1/courses/{course_id}",
        headers=admin_headers,
        json={"curriculum_profile_id": None},
    )
    assert unlink_resp.status_code == 200
    assert unlink_resp.json()["curriculum_profile_id"] is None

    relink_resp = await async_client.patch(
        f"/api/v1/courses/{course_id}",
        headers=admin_headers,
        json={"curriculum_profile_id": profile_id},
    )
    assert relink_resp.status_code == 200
    assert relink_resp.json()["curriculum_profile_id"] == profile_id


@pytest.mark.asyncio
async def test_course_json_import_auto_links_profile(
    async_client: AsyncClient,
    rbac_users: dict[str, User],
) -> None:
    """Direct JSON import with course_id auto-links the profile to the course."""
    admin_headers = _auth_header(rbac_users["admin"])

    course_resp = await async_client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "code": "GET4-THU-1800",
            "name": "GET 4 Jueves 18:00",
            "level": "A2",
            "academic_period": "2026-2027",
            "curriculum_profile_id": None,
        },
    )
    assert course_resp.status_code == 201
    course_id = course_resp.json()["id"]

    seed_payload = {
        "schema_version": "1.0",
        "profile": _profile_meta_dict("GET_JSON_COURSE"),
        "units": [
            {
                "code": "GJC-U1",
                "title": "Unit 1: Daily Routines",
                "unit_type": "book",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": None,
                "items": [
                    {
                        "code": "GJC-U1-V1",
                        "title": "Morning verbs",
                        "item_type": "vocabulary",
                        "target_content": {"vocabulary": ["wake up", "have breakfast"]},
                        "common_traps": [],
                        "scaffolding_rules": {
                            "support": "Word bank",
                            "core": "Multiple choice",
                            "plus": "Short recall",
                        },
                        "few_shot_examples": [{"archetype": "multiple_choice"}],
                        "recycles_item_codes": [],
                        "sort_order": 1,
                    }
                ],
            }
        ],
    }

    import_resp = await async_client.post(
        "/api/v1/homework/curriculum/import-json",
        headers=admin_headers,
        json={
            "seed_json": seed_payload,
            "dry_run": False,
            "course_id": course_id,
        },
    )
    assert import_resp.status_code == 200, import_resp.text
    imp = import_resp.json()
    assert imp["valid"] is True
    assert imp["assigned_course_id"] == course_id
    assert imp["profile_id"] is not None

    detail_resp = await async_client.get(
        f"/api/v1/courses/{course_id}", headers=admin_headers
    )
    assert detail_resp.status_code == 200
    assert detail_resp.json()["curriculum_profile_id"] == imp["profile_id"]
    assert detail_resp.json()["curriculum_profile_code"] == "GET_JSON_COURSE"


@pytest.mark.asyncio
async def test_teacher_curriculum_upload_and_manual_edit_of_published_profile(
    async_client: AsyncClient,
    db_session: AsyncSession,
    rbac_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Teachers can ingest/publish curricula for assigned courses and edit them manually."""
    from app.core.config import settings
    from app.models.academic import Course, CourseTeacher

    monkeypatch.setattr(settings, "CELERY_TASK_ALWAYS_EAGER", True)
    monkeypatch.setattr(
        "app.homework.ingestion_service.HomeworkAIServiceClient",
        FakeCurriculumIngestAIClient,
    )

    teacher = rbac_users["teacher"]
    admin_headers = _auth_header(rbac_users["admin"])
    teacher_headers = _auth_header(teacher)

    # Create assigned course and unassigned course
    assigned_course = Course(
        code="T-GET5-MON",
        name="GET 5 Lunes Docente",
        level="A2+",
        academic_period="2026-2027",
        curriculum_profile_id=None,
    )
    other_course = Course(
        code="T-GET5-OTHER",
        name="GET 5 Otro Docente",
        level="A2+",
        academic_period="2026-2027",
        curriculum_profile_id=None,
    )
    db_session.add_all([assigned_course, other_course])
    await db_session.flush()
    db_session.add(CourseTeacher(course_id=assigned_course.id, teacher_id=teacher.id))
    await db_session.commit()

    # Teacher CANNOT target an unassigned course
    forbidden_upload = await async_client.post(
        "/api/v1/homework/curriculum/ingest",
        headers=teacher_headers,
        files={"files": ("booklet.txt", b"Unit 1", "text/plain")},
        data={
            "profile_metadata": json.dumps(_profile_meta_dict("GET_5_TEACH")),
            "course_id": str(other_course.id),
        },
    )
    assert forbidden_upload.status_code == 403

    # Teacher CAN upload, review, and publish for their assigned course
    upload_resp = await async_client.post(
        "/api/v1/homework/curriculum/ingest",
        headers=teacher_headers,
        files={"files": ("booklet.txt", b"Unit 1 Animals", "text/plain")},
        data={
            "profile_metadata": json.dumps(_profile_meta_dict("GET_5_TEACH")),
            "course_id": str(assigned_course.id),
        },
    )
    assert upload_resp.status_code == 202, upload_resp.text
    job_id = upload_resp.json()["job_id"]

    pub_resp = await async_client.post(
        f"/api/v1/homework/curriculum/ingest/{job_id}/publish",
        headers=teacher_headers,
    )
    assert pub_resp.status_code == 200, pub_resp.text
    profile_id = pub_resp.json()["profile_id"]
    assert profile_id is not None
    assert pub_resp.json()["assigned_course_id"] == str(assigned_course.id)

    # Load published curriculum for manual editing
    editor_resp = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{profile_id}/editor",
        headers=teacher_headers,
    )
    assert editor_resp.status_code == 200, editor_resp.text
    editor_payload = editor_resp.json()
    assert editor_payload["protected_item_codes"] == []
    seed = editor_payload["seed_json"]

    # Manually edit profile metadata, edit existing item, and add a second item
    seed["profile"]["name"] = "GET 5 Editado a Mano"
    seed["profile"]["hint_language"] = "bilingual"
    seed["units"][0]["items"][0]["title"] = "Core Vocabulary (Manual Edit)"
    seed["units"][0]["items"].append(
        {
            "code": f"{seed['units'][0]['code']}-MANUAL-2",
            "title": "Extra Grammar Added Manually",
            "item_type": "grammar",
            "target_content": {"structures": ["used to"]},
            "common_traps": ["didn't use to"],
            "scaffolding_rules": {
                "support": "Choices",
                "core": "Fill blank",
                "plus": "Short production",
            },
            "few_shot_examples": [],
            "recycles_item_codes": [],
            "sort_order": 2,
        }
    )

    put_resp = await async_client.put(
        f"/api/v1/homework/curriculum/profiles/{profile_id}",
        headers=teacher_headers,
        json={"seed_json": seed, "delete_removed": True},
    )
    assert put_resp.status_code == 200, put_resp.text
    put_data = put_resp.json()
    assert put_data["load_report"]["profile_action"] == "updated"
    assert put_data["load_report"]["items_updated"] == 1
    assert put_data["load_report"]["items_created"] == 1
    assert put_data["seed_json"]["profile"]["name"] == "GET 5 Editado a Mano"
    assert put_data["seed_json"]["profile"]["hint_language"] == "bilingual"

    # Log the first item in a weekly log so it becomes protected against deletion
    tree_resp = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{profile_id}/tree",
        headers=teacher_headers,
    )
    assert tree_resp.status_code == 200
    items_in_tree = tree_resp.json()["units"][0]["items"]
    protected_item = items_in_tree[0]
    removable_item = items_in_tree[1]

    log_resp = await async_client.post(
        "/api/v1/homework/weekly-logs",
        headers=teacher_headers,
        json={
            "course_id": str(assigned_course.id),
            "week_start_date": "2026-11-09",
            "curriculum_item_ids": [protected_item["id"]],
        },
    )
    assert log_resp.status_code == 201

    # Re-fetch editor -> first item is protected
    editor_after = await async_client.get(
        f"/api/v1/homework/curriculum/profiles/{profile_id}/editor",
        headers=teacher_headers,
    )
    assert protected_item["code"] in editor_after.json()["protected_item_codes"]

    # Deleting the UNUSED second item succeeds
    seed_remove_unused = editor_after.json()["seed_json"]
    seed_remove_unused["units"][0]["items"] = [
        it
        for it in seed_remove_unused["units"][0]["items"]
        if it["code"] != removable_item["code"]
    ]
    del_ok = await async_client.put(
        f"/api/v1/homework/curriculum/profiles/{profile_id}",
        headers=teacher_headers,
        json={"seed_json": seed_remove_unused, "delete_removed": True},
    )
    assert del_ok.status_code == 200
    assert removable_item["code"] in del_ok.json()["deleted_item_codes"]

    # Attempting to delete the PROTECTED item fails cleanly with 409 CURRICULUM_ITEM_IN_USE
    seed_remove_protected = del_ok.json()["seed_json"]
    seed_remove_protected["units"][0]["items"] = [
        {
            "code": f"{seed_remove_protected['units'][0]['code']}-NEW-9",
            "title": "Replacement Item",
            "item_type": "vocabulary",
            "target_content": {},
            "common_traps": [],
            "scaffolding_rules": {},
            "few_shot_examples": [],
            "recycles_item_codes": [],
            "sort_order": 1,
        }
    ]
    del_blocked = await async_client.put(
        f"/api/v1/homework/curriculum/profiles/{profile_id}",
        headers=admin_headers,
        json={"seed_json": seed_remove_protected, "delete_removed": True},
    )
    assert del_blocked.status_code == 409
    assert del_blocked.json()["detail"]["error_code"] == "CURRICULUM_ITEM_IN_USE"

    # Teacher can also assign/unlink curriculum profile on their assigned course (not unassigned)
    link_ok = await async_client.patch(
        f"/api/v1/homework/courses/{assigned_course.id}/curriculum-profile",
        headers=teacher_headers,
        json={"curriculum_profile_id": profile_id},
    )
    assert link_ok.status_code == 200
    link_forbidden = await async_client.patch(
        f"/api/v1/homework/courses/{other_course.id}/curriculum-profile",
        headers=teacher_headers,
        json={"curriculum_profile_id": profile_id},
    )
    assert link_forbidden.status_code == 403
