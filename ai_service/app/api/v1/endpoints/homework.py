"""Internal FastAPI endpoints for Agente 3 Homework & Family Summary (HW-AI-02/03)."""

from fastapi import APIRouter, Depends, status

from app.core.internal_auth import verify_internal_api_key
from app.graphs.curriculum_ingestor import run_curriculum_ingestion_pipeline
from app.graphs.family_summary import run_family_summary_pipeline
from app.graphs.homework_generator import run_homework_generator_pipeline
from app.schemas.curriculum_ingest import (
    CurriculumIngestRequest,
    CurriculumIngestResponse,
)
from app.schemas.homework import (
    FamilySummaryOutput,
    FamilySummaryRequest,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
)

router = APIRouter()


@router.post(
    "/generate",
    response_model=HomeworkPackOutput,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_internal_api_key)],
    summary="Generate a curriculum-aligned, guardrail-validated homework pack",
    description=(
        "Executes homework_generator_graph (prepare_syllabus_context -> generate_pack "
        "-> deterministic_validator -> pedagogical_guardrail) with ZDR enforcement, "
        "zero PII, bounded retries (max 2), and BE-14 token/cost observability."
    ),
)
async def generate_homework_pack(
    payload: HomeworkGenerationRequest,
) -> HomeworkPackOutput:
    return await run_homework_generator_pipeline(payload)


@router.post(
    "/family-summary",
    response_model=FamilySummaryOutput,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_internal_api_key)],
    summary="Generate a warm, factual Spanish weekly summary for families",
    description=(
        "Executes family_summary_graph (fam_sum_v1.0) with ZDR enforcement, "
        "mobile reading cap (<40s), guilt-free Spanish tone, zero learning_band "
        "leakage, factual fidelity, bounded retries (max 2), and BE-14 token_usage."
    ),
)
async def generate_family_summary(
    payload: FamilySummaryRequest,
) -> FamilySummaryOutput:
    return await run_family_summary_pipeline(payload)


@router.post(
    "/curriculum/ingest",
    response_model=CurriculumIngestResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_internal_api_key)],
    summary="Extract and structure academy documents into a CurriculumSeedSchema v1.0",
    description=(
        "Executes curriculum_ingestor_graph (extract_and_chunk -> generate_structure "
        "-> validate_contract -> pedagogical_audit) with pypdf/python-docx extraction, "
        "mandatory PII redaction, ZDR enforcement, bounded retries (max 2), and "
        "BE-14 token/cost observability."
    ),
)
async def ingest_curriculum_documents(
    payload: CurriculumIngestRequest,
) -> CurriculumIngestResponse:
    return await run_curriculum_ingestion_pipeline(payload)
