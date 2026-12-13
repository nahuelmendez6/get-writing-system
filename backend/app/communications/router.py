"""FastAPI router for bidirectional teacher <-> parent communications (/api/v1/communications/*)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.communications.models import CommunicationScope
from app.communications.schemas import (
    CommunicationThreadDetailSchema,
    CommunicationThreadSummarySchema,
    MessageCreateRequest,
    ThreadCreateRequest,
    UnreadCountResponse,
)
from app.communications.service import CommunicationService
from app.core.database import get_db_session
from app.core.security import require_role
from app.models.academic import User, UserRole

router = APIRouter()
require_comm_participant = require_role(
    UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER, UserRole.PARENT
)


@router.post(
    "/threads",
    response_model=CommunicationThreadDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Create a group or individual teacher <-> parent communication thread",
)
async def create_communication_thread(
    payload: ThreadCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_comm_participant)],
) -> CommunicationThreadDetailSchema:
    """Create a group broadcast (teacher/admin) or individual thread (teacher/admin/parent)."""
    return await CommunicationService.create_thread(
        db, payload=payload, current_user=current_user
    )


@router.get(
    "/threads",
    response_model=list[CommunicationThreadSummarySchema],
    status_code=status.HTTP_200_OK,
    summary="List communication threads visible to the authenticated user",
)
async def list_communication_threads(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_comm_participant)],
    course_id: Annotated[uuid.UUID | None, Query()] = None,
    student_id: Annotated[uuid.UUID | None, Query()] = None,
    scope: Annotated[CommunicationScope | None, Query()] = None,
) -> list[CommunicationThreadSummarySchema]:
    """List group and individual communication threads scoped by user role."""
    return await CommunicationService.list_threads(
        db,
        current_user=current_user,
        course_id=course_id,
        student_id=student_id,
        scope=scope,
    )


@router.get(
    "/threads/{thread_id}",
    response_model=CommunicationThreadDetailSchema,
    status_code=status.HTTP_200_OK,
    summary="Get communication thread messages and mark as read",
)
async def get_communication_thread(
    thread_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_comm_participant)],
) -> CommunicationThreadDetailSchema:
    """Retrieve visible messages in a thread and update caller's read receipt."""
    return await CommunicationService.get_thread_detail(
        db, thread_id=thread_id, current_user=current_user
    )


@router.post(
    "/threads/{thread_id}/messages",
    response_model=CommunicationThreadDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Send a bidirectional reply in a communication thread",
)
async def reply_to_communication_thread(
    thread_id: uuid.UUID,
    payload: MessageCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_comm_participant)],
) -> CommunicationThreadDetailSchema:
    """Post a reply; parent replies to group notices stay private between teacher & that family."""
    return await CommunicationService.add_message(
        db, thread_id=thread_id, payload=payload, current_user=current_user
    )


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    status_code=status.HTTP_200_OK,
    summary="Get unread communication threads count",
)
async def get_unread_communications_count(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_comm_participant)],
) -> UnreadCountResponse:
    """Return unread thread count for the authenticated user."""
    return await CommunicationService.get_unread_count(
        db, current_user=current_user
    )
