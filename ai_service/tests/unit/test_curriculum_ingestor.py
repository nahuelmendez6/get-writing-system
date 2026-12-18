"""Unit & pipeline tests for DocumentExtractor and curriculum_ingestor_graph (HW-AI-04 / HW-QA-02)."""

from __future__ import annotations

import base64
import io
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from docx import Document as DocxDocument
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter

from app.core.document_extractor import MAX_FILE_BYTES, DocumentExtractor
from app.core.exceptions import DocumentExtractionError
from app.graphs.curriculum_ingestor.guardrails import audit_curriculum_pedagogy
from app.graphs.curriculum_ingestor.pipeline import run_curriculum_ingestion_pipeline
from app.main import app
from app.schemas.curriculum_ingest import (
    CurriculumDocumentInput,
    CurriculumIngestRequest,
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
)
from app.schemas.homework import HomeworkArchetype


def _sample_profile(code: str = "GET_2") -> CurriculumProfileSeedSchema:
    return CurriculumProfileSeedSchema(
        code=code,
        name="GET 2 (Team Up Now 2 + Pre-A1 Starters)",
        age_min=7,
        age_max=8,
        cefr_level="Pre-A1",
        session_minutes_target=10,
        exercises_per_daily_pack=7,
        exercises_per_friday_quiz=10,
        allowed_archetypes=[
            HomeworkArchetype.MULTIPLE_CHOICE,
            HomeworkArchetype.FILL_BLANK_BANK,
            HomeworkArchetype.WORD_UNSCRAMBLE,
            HomeworkArchetype.PHONICS_SOUND_MATCH,
        ],
        band_defaults={"support": {}, "core": {}, "plus": {}},
        tone_guidelines="Warm British English.",
    )


def _make_blank_pdf_bytes(num_pages: int = 2) -> bytes:
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_teacher_guide_docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Unit 1: At School", level=1)
    doc.add_paragraph(
        "Vocabulary targets: pencil case, rubber, classroom, maths, colour. "
        "Contact teacher@getidiomas.es or call +34 612 345 678."
    )
    doc.add_paragraph("Students: Hugo Garcia, Lucia Perez, Mateo Ruiz")
    table = doc.add_table(rows=3, cols=3)
    table.rows[0].cells[0].text = "Student Name"
    table.rows[0].cells[1].text = "Band"
    table.rows[0].cells[2].text = "Notes"
    table.rows[1].cells[0].text = "Hugo Garcia"
    table.rows[1].cells[1].text = "Support"
    table.rows[1].cells[2].text = "Needs word bank"
    table.rows[2].cells[0].text = "Lucia Perez"
    table.rows[2].cells[1].text = "Plus"
    table.rows[2].cells[2].text = "Strong spelling"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_document_extractor_detects_scanned_pdf_pages() -> None:
    pdf_bytes = _make_blank_pdf_bytes(num_pages=2)
    doc_in = CurriculumDocumentInput(
        filename="scanned_booklet.pdf",
        content_base64=base64.b64encode(pdf_bytes).decode("ascii"),
        doc_role="booklet",
    )
    batch = DocumentExtractor.extract_batch([doc_in])
    assert batch.summary.total_files == 1
    assert batch.summary.total_pages == 2
    assert batch.summary.suspected_scanned_pages == {"scanned_booklet.pdf": [1, 2]}
    assert any("escaneadas" in w.lower() for w in batch.warnings)


def test_document_extractor_docx_tables_and_teacher_guide_pii_redaction() -> None:
    docx_bytes = _make_teacher_guide_docx_bytes()
    doc_in = CurriculumDocumentInput(
        filename="GET 2 Monday (SOPHIE).docx",
        content_base64=base64.b64encode(docx_bytes).decode("ascii"),
        doc_role="teacher_guide",
    )
    batch = DocumentExtractor.extract_batch([doc_in])
    clean_text = batch.documents[0].clean_text

    assert "# Unit 1: At School" in clean_text
    assert "| Student Name | Band | Notes |" in clean_text
    # Real student names, email, and phone MUST be redacted
    assert "Hugo Garcia" not in clean_text
    assert "Lucia Perez" not in clean_text
    assert "Mateo Ruiz" not in clean_text
    assert "teacher@getidiomas.es" not in clean_text
    assert "612 345 678" not in clean_text
    assert batch.summary.total_pii_redacted >= 4


def test_document_extractor_rejects_corrupt_invalid_ext_and_oversized() -> None:
    # Invalid extension
    with pytest.raises(DocumentExtractionError):
        DocumentExtractor.extract_batch(
            [
                CurriculumDocumentInput(
                    filename="malware.exe",
                    content_base64=base64.b64encode(b"abc").decode("ascii"),
                    doc_role="other",
                )
            ]
        )

    # Corrupt PDF
    with pytest.raises(DocumentExtractionError):
        DocumentExtractor.extract_batch(
            [
                CurriculumDocumentInput(
                    filename="broken.pdf",
                    content_base64=base64.b64encode(b"not-a-pdf").decode("ascii"),
                    doc_role="booklet",
                )
            ]
        )

    # Oversized > 15 MB
    oversized = b"a" * (MAX_FILE_BYTES + 10)
    with pytest.raises(DocumentExtractionError):
        DocumentExtractor.extract_batch(
            [
                CurriculumDocumentInput(
                    filename="huge.txt",
                    content_base64=base64.b64encode(oversized).decode("ascii"),
                    doc_role="syllabus",
                )
            ]
        )


@pytest.mark.asyncio
async def test_curriculum_ingestor_graph_mock_and_update_mode() -> None:
    txt_bytes = (
        b"Unit 1: Classroom Colours\n"
        b"Vocabulary: rubber, pencil, ruler, desk, notebook, maths, favourite.\n"
        b"Bridging Module 1: Shop Talk\n"
        b"How much is the biscuit?\n"
    )
    request = CurriculumIngestRequest(
        profile=_sample_profile("GET_2"),
        documents=[
            CurriculumDocumentInput(
                filename="get2_booklet.txt",
                content_base64=base64.b64encode(txt_bytes).decode("ascii"),
                doc_role="booklet",
            )
        ],
        use_mock=True,
    )
    response = await run_curriculum_ingestion_pipeline(request)
    assert response.model_used == "mock"
    assert response.seed_json.schema_version == "1.0"
    assert response.seed_json.profile.code == "GET_2"
    assert len(response.seed_json.units) >= 1

    # Update mode must preserve all existing unit and item codes
    existing_json = response.seed_json.model_dump(mode="json")
    update_req = CurriculumIngestRequest(
        profile=_sample_profile("GET_2"),
        documents=request.documents,
        existing_curriculum_json=existing_json,
        use_mock=True,
    )
    update_resp = await run_curriculum_ingestion_pipeline(update_req)
    orig_units = {u.code for u in response.seed_json.units}
    orig_items = {i.code for u in response.seed_json.units for i in u.items}
    new_units = {u.code for u in update_resp.seed_json.units}
    new_items = {i.code for u in update_resp.seed_json.units for i in u.items}
    assert orig_units.issubset(new_units)
    assert orig_items.issubset(new_items)


@pytest.mark.asyncio
async def test_curriculum_ingestor_graph_retries_on_contract_error() -> None:
    """First LLM draft fails schema (bad code regex); retry succeeds cleanly."""
    profile = _sample_profile("GET_2")
    bad_draft: dict[str, Any] = {
        "schema_version": "1.0",
        "profile": profile.model_dump(mode="json"),
        "units": [
            {
                "code": "bad lowercase code",  # violates CODE_REGEX
                "title": "Unit 1",
                "unit_type": "book",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": None,
                "items": [],
            }
        ],
    }
    good_draft: dict[str, Any] = {
        "schema_version": "1.0",
        "profile": profile.model_dump(mode="json"),
        "units": [
            {
                "code": "GET2-U1",
                "title": "Unit 1: Classroom",
                "unit_type": "book",
                "term": 1,
                "sort_order": 1,
                "paired_unit_code": None,
                "items": [
                    {
                        "code": "GET2-U1-V1",
                        "title": "Classroom Objects",
                        "item_type": "vocabulary",
                        "target_content": {"vocabulary": ["rubber", "ruler"]},
                        "common_traps": ["Use 'rubber' in British English"],
                        "scaffolding_rules": {
                            "support": "Word bank",
                            "core": "Multiple choice",
                            "plus": "Recall",
                        },
                        "few_shot_examples": [{"archetype": "multiple_choice"}],
                        "recycles_item_codes": [],
                        "sort_order": 1,
                    }
                ],
            }
        ],
    }

    side_effects = [
        (bad_draft, "gemini-3-flash-preview", 100, 50),
        (good_draft, "gemini-3-flash-preview", 120, 60),
    ]
    mock_call = AsyncMock(side_effect=side_effects)

    req = CurriculumIngestRequest(
        profile=profile,
        documents=[
            CurriculumDocumentInput(
                filename="notes.txt",
                content_base64=base64.b64encode(b"Unit 1: Classroom").decode("ascii"),
                doc_role="booklet",
            )
        ],
        use_mock=False,
    )

    with patch(
        "app.graphs.curriculum_ingestor.nodes.call_curriculum_ingestor_llm",
        mock_call,
    ):
        resp = await run_curriculum_ingestion_pipeline(req)

    assert mock_call.call_count == 2
    assert resp.seed_json.units[0].code == "GET2-U1"
    assert resp.token_usage.input_tokens == 220
    assert resp.token_usage.output_tokens == 110


def test_pedagogical_audit_flags_americanisms_missing_examples_and_large_units() -> (
    None
):
    profile = _sample_profile("GET_2")
    items = [
        {
            "code": f"GET2-U1-V{idx}",
            "title": "My favorite color in math class" if idx == 1 else f"Item {idx}",
            "item_type": "vocabulary",
            "target_content": {"vocabulary": ["candy"] if idx == 1 else ["ruler"]},
            "common_traps": [],
            "scaffolding_rules": {"support": "ok"},  # missing core/plus
            "few_shot_examples": [],  # missing example
            "recycles_item_codes": [],
            "sort_order": idx,
        }
        for idx in range(1, 12)  # 11 items > 10 threshold
    ]
    seed = CurriculumSeedSchema.model_validate(
        {
            "schema_version": "1.0",
            "profile": profile.model_dump(mode="json"),
            "units": [
                {
                    "code": "GET2-U1",
                    "title": "Big Unit",
                    "unit_type": "book",
                    "term": 1,
                    "sort_order": 1,
                    "paired_unit_code": None,
                    "items": items,
                }
            ],
        }
    )
    warnings = audit_curriculum_pedagogy(seed, ["Página 3 escaneada"])
    joined = "\n".join(warnings).lower()
    assert "página 3 escaneada" in joined
    assert "americanismos" in joined
    assert "few_shot_examples" in joined
    assert "11 ítems" in joined


@pytest.mark.asyncio
async def test_internal_curriculum_ingest_endpoint_http() -> None:
    req = CurriculumIngestRequest(
        profile=_sample_profile("GET_2"),
        documents=[
            CurriculumDocumentInput(
                filename="unit1.md",
                content_base64=base64.b64encode(
                    b"# Unit 1: Colours and Numbers\nred, blue, green, yellow\n"
                ).decode("ascii"),
                doc_role="booklet",
            )
        ],
        use_mock=True,
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/internal/homework/curriculum/ingest",
            json=req.model_dump(mode="json"),
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["seed_json"]["profile"]["code"] == "GET_2"
    assert body["model_used"] == "mock"
    assert body["extraction_summary"]["total_files"] == 1


@pytest.mark.asyncio
async def test_ingestor_detects_and_normalizes_festivities_and_vacations() -> None:
    """Uploaded docs mentioning Halloween, Carnival, Easter, and Summer Review produce dedicated seasonal units."""
    req = CurriculumIngestRequest(
        profile=_sample_profile("GET_4"),
        documents=[
            CurriculumDocumentInput(
                filename="GET4_syllabus.md",
                content_base64=base64.b64encode(

                        b"# Unit 1: Everyday Life\nroutines, hobbies\n"
                        b"# Halloween Special\nspooky, pumpkin, costume\n"
                        b"# Carnival Workshop\nmask, parade, pancakes\n"
                        b"# Easter Egg Hunt\nbunny, spring, basket\n"
                        b"# Summer Holidays Review\nbeach, swimming pool, suncream\n"

                ).decode("ascii"),
                doc_role="syllabus",
            )
        ],
        use_mock=True,
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/internal/homework/curriculum/ingest",
            json=req.model_dump(mode="json"),
        )
    assert resp.status_code == 200, resp.text
    units = resp.json()["seed_json"]["units"]
    by_tag = {u["season_tag"]: u for u in units if u.get("season_tag")}

    assert "halloween" in by_tag
    assert by_tag["halloween"]["unit_type"] == "festivity"
    assert by_tag["halloween"]["term"] == 1

    assert "carnival" in by_tag
    assert by_tag["carnival"]["unit_type"] == "festivity"
    assert by_tag["carnival"]["term"] == 2

    assert "easter" in by_tag
    assert by_tag["easter"]["unit_type"] == "festivity"
    assert by_tag["easter"]["term"] == 2

    assert "summer" in by_tag
    assert by_tag["summer"]["unit_type"] == "summer_review"
    assert by_tag["summer"]["term"] == 4
