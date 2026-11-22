from fastapi import APIRouter

from app.api.v1.endpoints import consumption, health, rubrics

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(rubrics.router, prefix="/rubrics", tags=["Rubrics"])
api_router.include_router(
    consumption.router, prefix="/consumption", tags=["Consumption & Tokens"]
)
