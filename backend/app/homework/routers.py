from datetime import UTC, datetime

from fastapi import APIRouter, status

from app.core.config import settings
from app.homework.schemas import HomeworkModuleHealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HomeworkModuleHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Homework module health check",
    description=(
        "Verify that the isolated Homework Agent (Agente 3) module router "
        "is mounted under /api/v1/homework."
    ),
)
async def homework_module_health() -> HomeworkModuleHealthResponse:
    """Return operational status for the Homework Agent module."""
    return HomeworkModuleHealthResponse(
        module="homework",
        status="healthy",
        version=settings.VERSION,
        timestamp=datetime.now(UTC),
    )
