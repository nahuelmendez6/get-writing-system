from fastapi import APIRouter

from app.api.v1.endpoints import consumption, evaluate, health, homework, privacy

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(evaluate.router, tags=["Evaluation"])
api_router.include_router(privacy.router, tags=["Privacy & Compliance"])
api_router.include_router(
    consumption.router, prefix="/consumption", tags=["Consumption"]
)
api_router.include_router(
    homework.router, prefix="/homework", tags=["Homework"]
)
