"""Reusable Celery application configured with Redis broker & result backend."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "get_idiomas_backend",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.homework.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=False,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 2},
)
