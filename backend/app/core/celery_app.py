"""Reusable Celery application with Europe/Madrid Celery Beat schedules (HW-BE-06)."""

from celery import Celery
from celery.schedules import crontab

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
    timezone="Europe/Madrid",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=False,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 2},
    beat_schedule={
        # Nightly SRS pre-generation: 03:00 Tue-Fri (Europe/Madrid); Fri = friday_quiz
        "homework-nightly-pack-pregeneration": {
            "task": "homework.nightly_pregenerate_homework_packs",
            "schedule": crontab(hour=3, minute=0, day_of_week="tue,wed,thu,fri"),
        },
        # Midweek teacher alerts: Wednesday 20:00 (Europe/Madrid)
        "homework-midweek-teacher-alerts": {
            "task": "homework.evaluate_homework_teacher_alerts",
            "schedule": crontab(hour=20, minute=0, day_of_week="wed"),
            "kwargs": {"mode": "midweek"},
        },
        # End-of-week teacher alerts: Saturday 10:00 (Europe/Madrid)
        "homework-endweek-teacher-alerts": {
            "task": "homework.evaluate_homework_teacher_alerts",
            "schedule": crontab(hour=10, minute=0, day_of_week="sat"),
            "kwargs": {"mode": "end_of_week"},
        },
        # Sunday family summaries: Sunday 11:00 (Europe/Madrid)
        "homework-sunday-family-summaries": {
            "task": "homework.generate_sunday_family_summaries",
            "schedule": crontab(hour=11, minute=0, day_of_week="sun"),
        },
    },
)
