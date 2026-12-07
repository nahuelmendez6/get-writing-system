"""Internal FastAPI endpoints for Agente 3 Homework generation (HW-AI-02)."""

from fastapi import APIRouter, Depends, status

from app.core.internal_auth import verify_internal_api_key
from app.graphs.homework_generator import run_homework_generator_pipeline
from app.schemas.homework import HomeworkGenerationRequest, HomeworkPackOutput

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
