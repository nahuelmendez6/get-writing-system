"""SuperAdmin-only Backoffice & Control Panel endpoints (/api/v1/admin/*)."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

import httpx
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.communications.models import CommunicationThread
from app.core.audit import record_audit_event
from app.core.config import settings
from app.core.consumption import ConsumptionManager
from app.core.database import get_db_session
from app.core.logging import logger
from app.core.security import require_superadmin
from app.homework.models import (
    CurriculumIngestionJob,
    CurriculumIngestionStatus,
    CurriculumProfile,
    FamilySummaryStatus,
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackStatus,
    TeacherAlert,
    WeeklyClassLog,
    WeeklyFamilySummary,
    WeeklyLogStatus,
)
from app.homework.tasks import (
    evaluate_homework_teacher_alerts,
    generate_sunday_family_summaries,
    nightly_pregenerate_homework_packs,
)
from app.models.academic import Course, User, UserRole
from app.models.audit import AuditLogLevel, SystemAuditLog
from app.schemas.admin import (
    AdminOverviewResponse,
    AllowedManualTaskKey,
    AuditLogEntrySchema,
    AuditLogListResponse,
    HomeworkOpsMetricsSchema,
    ObservabilityLinksSchema,
    ScheduledTaskInfoSchema,
    ServiceHealthItem,
    SystemHealthDetailResponse,
    TriggerTaskRequest,
    TriggerTaskResponse,
    UserRoleCountsSchema,
)

router = APIRouter()

MANUAL_TASK_CATALOG: tuple[ScheduledTaskInfoSchema, ...] = (
    ScheduledTaskInfoSchema(
        task_key="nightly_packs",
        task_name="homework.nightly_pregenerate_homework_packs",
        label="Pre-generación nocturna de packs IA",
        description=(
            "Genera los packs diarios SRS y los Friday Quizzes pendientes para "
            "todos los alumnos con parte semanal publicado."
        ),
        schedule="Mar–Vie 03:00 (Europe/Madrid)",
    ),
    ScheduledTaskInfoSchema(
        task_key="alerts_midweek",
        task_name="homework.evaluate_homework_teacher_alerts",
        label="Evaluar alertas docentes (Mitad de semana)",
        description=(
            "Detecta alumnos inactivos o con alta tasa de error y genera alertas "
            "pedagógicas idempotentes para los profesores."
        ),
        schedule="Miércoles 20:00 (Europe/Madrid)",
    ),
    ScheduledTaskInfoSchema(
        task_key="alerts_end_of_week",
        task_name="homework.evaluate_homework_teacher_alerts",
        label="Evaluar alertas docentes (Fin de semana)",
        description=(
            "Cierre semanal de alertas pedagógicas antes de los informes a familias."
        ),
        schedule="Sábado 10:00 (Europe/Madrid)",
    ),
    ScheduledTaskInfoSchema(
        task_key="sunday_family_summaries",
        task_name="homework.generate_sunday_family_summaries",
        label="Generar resúmenes semanales para familias",
        description=(
            "Genera borradores de resúmenes semanales en español con IA para "
            "revisión docente y envío a familias."
        ),
        schedule="Domingo 11:00 (Europe/Madrid)",
    ),
)


async def _probe_database(db: AsyncSession) -> ServiceHealthItem:
    start = time.perf_counter()
    try:
        from sqlalchemy import text

        await db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return ServiceHealthItem(
            name="PostgreSQL / Database",
            status="healthy",
            latency_ms=latency_ms,
            detail="Conexión SQL activa y respondiendo correctamente.",
        )
    except Exception as exc:
        logger.warning("Admin health probe DB failed: %s", str(exc))
        return ServiceHealthItem(
            name="PostgreSQL / Database",
            status="unavailable",
            latency_ms=None,
            detail=f"Error de conexión a base de datos: {type(exc).__name__}",
        )


async def _probe_redis() -> ServiceHealthItem:
    start = time.perf_counter()
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
        try:
            await client.ping()
        finally:
            await client.aclose()
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return ServiceHealthItem(
            name="Redis Broker / Cache",
            status="healthy",
            latency_ms=latency_ms,
            detail="Broker Redis conectado y respondiendo a PING.",
        )
    except Exception as exc:
        return ServiceHealthItem(
            name="Redis Broker / Cache",
            status="unavailable",
            latency_ms=None,
            detail=f"Redis no accesible ({type(exc).__name__}).",
        )


async def _probe_ai_service() -> ServiceHealthItem:
    start = time.perf_counter()
    url = f"{settings.AI_SERVICE_URL.rstrip('/')}/health"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(url)
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        if resp.status_code == 200:
            return ServiceHealthItem(
                name="AI Service (LangGraph)",
                status="healthy",
                latency_ms=latency_ms,
                detail="Microservicio de IA operativo.",
            )
        return ServiceHealthItem(
            name="AI Service (LangGraph)",
            status="degraded",
            latency_ms=latency_ms,
            detail=f"Respuesta HTTP {resp.status_code} en /health.",
        )
    except Exception as exc:
        return ServiceHealthItem(
            name="AI Service (LangGraph)",
            status="unavailable",
            latency_ms=None,
            detail=f"Microservicio de IA inaccesible ({type(exc).__name__}).",
        )


async def _probe_celery_workers(redis_healthy: bool) -> ServiceHealthItem:
    if settings.CELERY_TASK_ALWAYS_EAGER:
        return ServiceHealthItem(
            name="Celery Workers",
            status="healthy",
            latency_ms=0.0,
            detail="Modo síncrono (CELERY_TASK_ALWAYS_EAGER=true).",
        )
    if not redis_healthy:
        return ServiceHealthItem(
            name="Celery Workers",
            status="unavailable",
            latency_ms=None,
            detail="Sin conexión al broker Redis; no se pueden inspeccionar workers.",
        )

    def _ping_workers() -> dict[str, Any] | None:
        from app.core.celery_app import celery_app

        inspector = celery_app.control.inspect(timeout=1.0)
        return inspector.ping()

    start = time.perf_counter()
    try:
        workers = await asyncio.wait_for(asyncio.to_thread(_ping_workers), timeout=2.0)
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        if workers:
            count = len(workers)
            names = ", ".join(sorted(workers.keys()))
            return ServiceHealthItem(
                name="Celery Workers",
                status="healthy",
                latency_ms=latency_ms,
                detail=f"{count} worker(s) activo(s): {names}",
            )
        return ServiceHealthItem(
            name="Celery Workers",
            status="degraded",
            latency_ms=latency_ms,
            detail="Broker activo pero no respondieron workers Celery.",
        )
    except Exception as exc:
        return ServiceHealthItem(
            name="Celery Workers",
            status="unavailable",
            latency_ms=None,
            detail=f"No se pudo contactar con workers Celery ({type(exc).__name__}).",
        )


def _probe_smtp() -> ServiceHealthItem:
    if not settings.SMTP_HOST.strip():
        return ServiceHealthItem(
            name="Correo SMTP",
            status="unconfigured",
            latency_ms=None,
            detail="SMTP_HOST no configurado (envío de emails desactivado).",
        )
    return ServiceHealthItem(
        name="Correo SMTP",
        status="healthy",
        latency_ms=None,
        detail=(
            f"Configurado en {settings.SMTP_HOST}:{settings.SMTP_PORT} "
            f"(TLS={settings.SMTP_USE_TLS})."
        ),
    )


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get master SuperAdmin dashboard overview",
)
async def get_admin_overview(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> AdminOverviewResponse:
    """Return aggregated institutional, operational, AI cost, and error KPIs."""
    # Users breakdown by role + active state
    role_rows = (
        await db.execute(
            select(User.role, User.is_active, func.count(User.id)).group_by(
                User.role, User.is_active
            )
        )
    ).all()
    user_counts = UserRoleCountsSchema()
    for role_val, is_active, cnt in role_rows:
        count_int = int(cnt)
        user_counts.total += count_int
        if is_active:
            user_counts.active += count_int
        else:
            user_counts.inactive += count_int
        if role_val == UserRole.SUPERADMIN:
            user_counts.superadmin += count_int
        elif role_val == UserRole.ADMIN:
            user_counts.admin += count_int
        elif role_val == UserRole.TEACHER:
            user_counts.teacher += count_int
        elif role_val == UserRole.STUDENT:
            user_counts.student += count_int
        elif role_val == UserRole.PARENT:
            user_counts.parent += count_int

    # Courses active vs inactive
    course_rows = (
        await db.execute(
            select(Course.is_active, func.count(Course.id)).group_by(Course.is_active)
        )
    ).all()
    active_courses = 0
    inactive_courses = 0
    for is_active, cnt in course_rows:
        if is_active:
            active_courses = int(cnt)
        else:
            inactive_courses = int(cnt)

    # Homework packs by status
    pack_rows = (
        await db.execute(
            select(HomeworkPack.status, func.count(HomeworkPack.id)).group_by(
                HomeworkPack.status
            )
        )
    ).all()
    pack_map = {row[0]: int(row[1]) for row in pack_rows}

    total_attempts = int(
        (await db.execute(select(func.count(HomeworkAttempt.id)))).scalar_one() or 0
    )
    weekly_logs_published = int(
        (
            await db.execute(
                select(func.count(WeeklyClassLog.id)).where(
                    WeeklyClassLog.status == WeeklyLogStatus.PUBLISHED
                )
            )
        ).scalar_one()
        or 0
    )
    open_teacher_alerts = int(
        (
            await db.execute(
                select(func.count(TeacherAlert.id)).where(TeacherAlert.resolved_at.is_(None))
            )
        ).scalar_one()
        or 0
    )

    summary_rows = (
        await db.execute(
            select(
                WeeklyFamilySummary.status, func.count(WeeklyFamilySummary.id)
            ).group_by(WeeklyFamilySummary.status)
        )
    ).all()
    summary_map = {row[0]: int(row[1]) for row in summary_rows}

    curriculum_profiles = int(
        (await db.execute(select(func.count(CurriculumProfile.id)))).scalar_one() or 0
    )
    ingestion_jobs_failed = int(
        (
            await db.execute(
                select(func.count(CurriculumIngestionJob.id)).where(
                    CurriculumIngestionJob.status == CurriculumIngestionStatus.FAILED
                )
            )
        ).scalar_one()
        or 0
    )
    communication_threads = int(
        (await db.execute(select(func.count(CommunicationThread.id)))).scalar_one() or 0
    )

    homework_metrics = HomeworkOpsMetricsSchema(
        total_packs=sum(pack_map.values()),
        ready_packs=pack_map.get(HomeworkPackStatus.READY, 0)
        + pack_map.get(HomeworkPackStatus.IN_PROGRESS, 0),
        completed_packs=pack_map.get(HomeworkPackStatus.COMPLETED, 0),
        failed_packs=pack_map.get(HomeworkPackStatus.FAILED, 0),
        total_attempts=total_attempts,
        weekly_logs_published=weekly_logs_published,
        open_teacher_alerts=open_teacher_alerts,
        family_summaries_draft=summary_map.get(FamilySummaryStatus.DRAFT, 0),
        family_summaries_sent=summary_map.get(FamilySummaryStatus.SENT, 0),
        curriculum_profiles=curriculum_profiles,
        ingestion_jobs_failed=ingestion_jobs_failed,
        communication_threads=communication_threads,
    )

    consumption_summary = await ConsumptionManager.get_summary(db)
    budget_status = await ConsumptionManager.get_budget_status(db)

    since_24h = datetime.now(UTC) - timedelta(hours=24)
    recent_error_count_24h = int(
        (
            await db.execute(
                select(func.count(SystemAuditLog.id)).where(
                    SystemAuditLog.level == AuditLogLevel.ERROR.value,
                    SystemAuditLog.created_at >= since_24h,
                )
            )
        ).scalar_one()
        or 0
    )

    return AdminOverviewResponse(
        generated_at=datetime.now(UTC),
        environment=settings.ENVIRONMENT,
        version=settings.VERSION,
        users=user_counts,
        active_courses=active_courses,
        inactive_courses=inactive_courses,
        homework=homework_metrics,
        consumption_summary=consumption_summary,
        budget_status=budget_status,
        recent_error_count_24h=recent_error_count_24h,
        observability_links=ObservabilityLinksSchema(
            dozzle_url=settings.DOZZLE_PUBLIC_URL.strip() or None,
            flower_url=settings.FLOWER_PUBLIC_URL.strip() or None,
        ),
    )


@router.get(
    "/health",
    response_model=SystemHealthDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Deep infrastructure health check (SUPERADMIN only)",
)
async def get_deep_system_health(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> SystemHealthDetailResponse:
    """Probe PostgreSQL, Redis, AI Service, Celery workers, and SMTP config."""
    db_probe, redis_probe, ai_probe = await asyncio.gather(
        _probe_database(db),
        _probe_redis(),
        _probe_ai_service(),
    )
    celery_probe = await _probe_celery_workers(redis_probe.status == "healthy")
    smtp_probe = _probe_smtp()

    services = [db_probe, redis_probe, ai_probe, celery_probe, smtp_probe]
    overall: Literal["healthy", "degraded"] = (
        "healthy"
        if all(s.status in ("healthy", "unconfigured") for s in services)
        else "degraded"
    )
    return SystemHealthDetailResponse(
        overall_status=overall,
        environment=settings.ENVIRONMENT,
        version=settings.VERSION,
        checked_at=datetime.now(UTC),
        services=services,
    )


@router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
    status_code=status.HTTP_200_OK,
    summary="List filterable system audit and operational logs (SUPERADMIN only)",
)
async def list_audit_logs(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    _superadmin: Annotated[User, Depends(require_superadmin)],
    level: Annotated[Literal["INFO", "WARNING", "ERROR"] | None, Query()] = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditLogListResponse:
    """Return paginated, sanitized operational/security audit logs."""
    filters = []
    if level is not None:
        filters.append(SystemAuditLog.level == level)
    if category is not None and category.strip():
        filters.append(SystemAuditLog.category == category.strip().lower())
    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                SystemAuditLog.action.ilike(pattern),
                SystemAuditLog.message.ilike(pattern),
                SystemAuditLog.category.ilike(pattern),
            )
        )

    count_stmt = select(func.count(SystemAuditLog.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)

    rows_stmt = (
        select(SystemAuditLog, User.full_name)
        .outerjoin(User, User.id == SystemAuditLog.actor_user_id)
        .order_by(desc(SystemAuditLog.created_at))
        .limit(limit)
        .offset(offset)
    )
    if filters:
        rows_stmt = rows_stmt.where(*filters)

    results = (await db.execute(rows_stmt)).all()
    items = [
        AuditLogEntrySchema(
            id=log.id,
            level=log.level,  # type: ignore[arg-type]
            category=log.category,
            action=log.action,
            message=log.message,
            actor_user_id=log.actor_user_id,
            actor_name=actor_name,
            actor_role=log.actor_role,
            target_type=log.target_type,
            target_id=log.target_id,
            ip_address=log.ip_address,
            details_json=log.details_json,
            created_at=log.created_at,
        )
        for log, actor_name in results
    ]

    return AuditLogListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/tasks",
    response_model=list[ScheduledTaskInfoSchema],
    status_code=status.HTTP_200_OK,
    summary="List scheduled and manually triggerable Celery tasks (SUPERADMIN only)",
)
async def list_scheduled_tasks(
    _superadmin: Annotated[User, Depends(require_superadmin)],
) -> list[ScheduledTaskInfoSchema]:
    """Return the allowlisted catalog of operational Celery jobs."""
    return list(MANUAL_TASK_CATALOG)


def _dispatch_manual_task(task_key: AllowedManualTaskKey) -> Any:
    if task_key == "nightly_packs":
        return nightly_pregenerate_homework_packs.apply_async()
    if task_key == "alerts_midweek":
        return evaluate_homework_teacher_alerts.apply_async(
            kwargs={"mode": "midweek"}
        )
    if task_key == "alerts_end_of_week":
        return evaluate_homework_teacher_alerts.apply_async(
            kwargs={"mode": "end_of_week"}
        )
    return generate_sunday_family_summaries.apply_async()


@router.post(
    "/tasks/trigger",
    response_model=TriggerTaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Manually enqueue an allowlisted operational Celery task (SUPERADMIN only)",
)
async def trigger_operational_task(
    payload: TriggerTaskRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    superadmin: Annotated[User, Depends(require_superadmin)],
) -> TriggerTaskResponse:
    """Dispatch an allowlisted Celery task and log the action to system_audit_logs."""
    client_ip = request.client.host if request.client else "unknown"
    try:
        async_result = await asyncio.to_thread(_dispatch_manual_task, payload.task_key)
        task_id = str(getattr(async_result, "id", "")) or None
        is_eager = settings.CELERY_TASK_ALWAYS_EAGER
        preview: dict[str, Any] | None = None
        if (
            is_eager
            and hasattr(async_result, "result")
            and isinstance(async_result.result, dict)
        ):
            preview = async_result.result

        status_label: Literal["queued", "executed_sync"] = (
            "executed_sync" if is_eager else "queued"
        )
        msg = (
            f"Tarea '{payload.task_key}' ejecutada en modo síncrono."
            if is_eager
            else f"Tarea '{payload.task_key}' encolada correctamente en Celery."
        )
        await record_audit_event(
            db,
            category="celery",
            action="celery.task_triggered",
            message=msg,
            level=AuditLogLevel.INFO,
            actor_user_id=superadmin.id,
            actor_role=superadmin.role.value,
            target_type="celery_task",
            target_id=task_id or payload.task_key,
            ip_address=client_ip,
            details={"task_key": payload.task_key, "mode": status_label},
            commit=True,
        )
        return TriggerTaskResponse(
            task_key=payload.task_key,
            celery_task_id=task_id,
            status=status_label,
            message=msg,
            result_preview=preview,
        )
    except Exception as exc:
        logger.error(
            "Failed to dispatch manual Celery task %s: %s",
            payload.task_key,
            str(exc),
        )
        await record_audit_event(
            db,
            category="celery",
            action="celery.task_trigger_failed",
            message=(
                f"Fallo al encolar tarea '{payload.task_key}': "
                f"{type(exc).__name__}."
            ),
            level=AuditLogLevel.ERROR,
            actor_user_id=superadmin.id,
            actor_role=superadmin.role.value,
            target_type="celery_task",
            target_id=payload.task_key,
            ip_address=client_ip,
            details={"task_key": payload.task_key, "error": type(exc).__name__},
            commit=True,
        )
        return TriggerTaskResponse(
            task_key=payload.task_key,
            celery_task_id=None,
            status="failed",
            message=(
                f"No se pudo encolar la tarea '{payload.task_key}'. "
                "Comprueba que Redis y Celery Worker estén activos."
            ),
            result_preview=None,
        )
