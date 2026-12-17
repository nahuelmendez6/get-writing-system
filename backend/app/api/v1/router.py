from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    consumption,
    courses,
    feedback,
    health,
    parent,
    rubrics,
    users,
)
from app.communications.router import router as communications_router
from app.homework.routers import router as homework_router

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(
    admin.router, prefix="/admin", tags=["SuperAdmin Backoffice"]
)
api_router.include_router(
    feedback.router, prefix="/feedback", tags=["Feedback & Bug Reports"]
)
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(courses.router, prefix="/courses", tags=["Courses"])
api_router.include_router(parent.router, prefix="/parent", tags=["Parent Portal"])
api_router.include_router(
    communications_router, prefix="/communications", tags=["Communications"]
)
api_router.include_router(rubrics.router, prefix="/rubrics", tags=["Rubrics"])
api_router.include_router(
    consumption.router, prefix="/consumption", tags=["Consumption & Tokens"]
)
api_router.include_router(homework_router, prefix="/homework", tags=["Homework"])
