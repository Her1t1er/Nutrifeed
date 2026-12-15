"""Celery application. With CELERY_BROKER_URL unset (development/tests) tasks run eagerly in-process;
in production point it at Redis/RabbitMQ and run ``celery -A app.workers.celery_app worker``."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("nutrifeed", broker=settings.celery_broker_url or "memory://",
                    backend=settings.celery_result_backend or None,
                    include=["app.workers.dataset_tasks", "app.workers.model_tasks",
                             "app.workers.maintenance_tasks"])
celery_app.conf.update(
    task_always_eager=not settings.celery_broker_url,
    task_eager_propagates=True,
    task_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    beat_schedule={
        "review-pending-training-examples": {"task": "dataset.review_pending", "schedule": crontab(minute=0)},
        "purge-expired-meal-images": {"task": "maintenance.purge_expired_meal_images",
                                      "schedule": crontab(hour=2, minute=30)},
    },
)
