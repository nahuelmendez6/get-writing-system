"""Endpoints for staff bug reports & suggestions (submit: staff; view/manage: SUPERADMIN only)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.security import require_role, require_superadmin
from app.models.academic import User, UserRole
from app.models.audit import AuditLogLevel
from app.models.feedback import (
    FeedbackReport,
    FeedbackReportType,
    FeedbackStatus,
)
from app.schemas.auth import MessageResponse
from app.schemas.feedback import (
    FeedbackCreateRequest,
    FeedbackListResponse,
    FeedbackPriorityLiteral,
    FeedbackReportItemSchema,
    FeedbackStatusLiteral,
    FeedbackSubmitResponse,
    FeedbackTypeLiteral,
    FeedbackUpdateRequest,
)

router = APIRouter()
require_staff = require_role(UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER)


@router.post(
    "",
    response_model=FeedbackSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a bug report or suggestion (TEACHER, ADMIN, SUPERADMIN)",
)
async def submit_feedback_report(
    payload: FeedbackCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(require_staff)],
) -> FeedbackSubmitResponse:
    """Create a private bug report or suggestion visible only to SuperAdmin."""
    report = FeedbackReport(
        reporter_user_id=current_user.id,
        reporter_name=current_user.full_name,
        reporter_email=current_user.email,
        reporter_role=current_user.role.value,
        report_type=payload.report_type,
        priority=payload.priority,
        title=payload.title,
        description=payload.description,
        page_url=payload.page_url,
        status=FeedbackStatus.OPEN.value,
    )
    db.add(report)
    await db.flush()

    await record_audit_event(
        db,
        category="feedback",
        action="feedback.submitted",
        message=(
            f"Nuevo reporte ({payload.report_type}, prioridad {payload.priority}) "
            f"enviado por rol '{current_user.role.value}'."
        ),
        level=AuditLogLevel.INFO,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        target_type="feedback_report",
        target_id=str(report.id),
        details={
            "report_type": payload.report_type,
            "priority": payload.priority,
        },
    )
    await db.commit()
    await db.refresh(report)

    kind_label = "bug" if payload.report_type == "bug" else "sugerencia"
    return FeedbackSubmitResponse(
        id=report.id,
        report_type=payload.report_type,
        priority=payload.priority,
        title=report.title,
        status=FeedbackStatus.OPEN.value,
        created_at=report.created_at,
        message=(
            f"Gracias, tu reporte de {kind_label} fue enviado al equipo técnico "
            "(SuperAdmin)."
        ),
    )


@router.get(
    "",
    response_model=FeedbackListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all submitted bug reports and suggestions (SUPERADMIN only)",
)
async def list_feedback_reports(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
    report_type: Annotated[FeedbackTypeLiteral | None, Query()] = None,
    report_status: Annotated[
        FeedbackStatusLiteral | None, Query(alias="status")
    ] = None,
    priority: Annotated[FeedbackPriorityLiteral | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> FeedbackListResponse:
    """Return filterable feedback reports strictly for SUPERADMIN."""
    filters = []
    if report_type is not None:
        filters.append(FeedbackReport.report_type == report_type)
    if report_status is not None:
        filters.append(FeedbackReport.status == report_status)
    if priority is not None:
        filters.append(FeedbackReport.priority == priority)
    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                FeedbackReport.title.ilike(pattern),
                FeedbackReport.description.ilike(pattern),
                FeedbackReport.reporter_name.ilike(pattern),
                FeedbackReport.page_url.ilike(pattern),
            )
        )

    count_stmt = select(func.count(FeedbackReport.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)

    open_count = int(
        (
            await db.execute(
                select(func.count(FeedbackReport.id)).where(
                    FeedbackReport.status.in_(
                        (FeedbackStatus.OPEN.value, FeedbackStatus.IN_REVIEW.value)
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    bug_count = int(
        (
            await db.execute(
                select(func.count(FeedbackReport.id)).where(
                    FeedbackReport.report_type == FeedbackReportType.BUG.value
                )
            )
        ).scalar_one()
        or 0
    )
    suggestion_count = int(
        (
            await db.execute(
                select(func.count(FeedbackReport.id)).where(
                    FeedbackReport.report_type == FeedbackReportType.SUGGESTION.value
                )
            )
        ).scalar_one()
        or 0
    )

    rows_stmt = (
        select(FeedbackReport)
        .order_by(desc(FeedbackReport.created_at))
        .limit(limit)
        .offset(offset)
    )
    if filters:
        rows_stmt = rows_stmt.where(*filters)

    rows = list((await db.execute(rows_stmt)).scalars().all())
    return FeedbackListResponse(
        items=[FeedbackReportItemSchema.model_validate(r) for r in rows],
        total=total,
        open_count=open_count,
        bug_count=bug_count,
        suggestion_count=suggestion_count,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/{report_id}",
    response_model=FeedbackReportItemSchema,
    status_code=status.HTTP_200_OK,
    summary="Update triage status, priority, or internal notes (SUPERADMIN only)",
)
async def update_feedback_report(
    report_id: uuid.UUID,
    payload: FeedbackUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    superadmin: Annotated[User, Depends(require_superadmin)],
) -> FeedbackReportItemSchema:
    """Update status/notes on a feedback item (strictly SUPERADMIN)."""
    report = (
        await db.execute(
            select(FeedbackReport).where(FeedbackReport.id == report_id)
        )
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError(
            message="Reporte no encontrado.",
            details={"report_id": str(report_id)},
        )

    if payload.status is not None:
        report.status = payload.status
        if payload.status == FeedbackStatus.RESOLVED.value:
            report.resolved_at = datetime.now(UTC)
        elif payload.status in (
            FeedbackStatus.OPEN.value,
            FeedbackStatus.IN_REVIEW.value,
        ):
            report.resolved_at = None

    if payload.priority is not None:
        report.priority = payload.priority

    if "admin_notes" in payload.model_fields_set:
        report.admin_notes = payload.admin_notes

    await record_audit_event(
        db,
        category="feedback",
        action="feedback.updated",
        message=(
            f"Reporte actualizado (estado='{report.status}', "
            f"prioridad='{report.priority}')."
        ),
        level=AuditLogLevel.INFO,
        actor_user_id=superadmin.id,
        actor_role=superadmin.role.value,
        target_type="feedback_report",
        target_id=str(report.id),
        details={"status": report.status, "priority": report.priority},
    )
    await db.commit()
    await db.refresh(report)
    return FeedbackReportItemSchema.model_validate(report)


@router.delete(
    "/{report_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a feedback report (SUPERADMIN only)",
)
async def delete_feedback_report(
    report_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    superadmin: Annotated[User, Depends(require_superadmin)],
) -> MessageResponse:
    """Delete a feedback report (strictly SUPERADMIN)."""
    report = (
        await db.execute(
            select(FeedbackReport).where(FeedbackReport.id == report_id)
        )
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError(
            message="Reporte no encontrado.",
            details={"report_id": str(report_id)},
        )

    await db.delete(report)
    await record_audit_event(
        db,
        category="feedback",
        action="feedback.deleted",
        message="Reporte de feedback eliminado por SuperAdmin.",
        level=AuditLogLevel.INFO,
        actor_user_id=superadmin.id,
        actor_role=superadmin.role.value,
        target_type="feedback_report",
        target_id=str(report_id),
    )
    await db.commit()
    return MessageResponse(message="Reporte eliminado correctamente.")
