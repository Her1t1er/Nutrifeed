"""Data retention: delete meal photos older than MEAL_IMAGE_RETENTION_DAYS (0 = disabled).
Meal records, confirmed foods and nutrition results are kept; consented training copies follow their own
consent lifecycle and are not affected."""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.database.base import utcnow
from app.database.session import session_scope
from app.models.meal import MealImage
from app.services import audit_service, image_service
from app.workers.celery_app import celery_app

logger = logging.getLogger("nutrifeed.workers")


def purge_expired(db) -> list[str]:
    days = get_settings().meal_image_retention_days
    if days <= 0:
        return []
    cutoff = utcnow() - timedelta(days=days)
    keys = []
    for img in db.scalars(select(MealImage).where(MealImage.created_at < cutoff)).all():
        keys.append(img.storage_key)
        db.delete(img)
    if keys:
        audit_service.record(db, None, "retention.purge_meal_images", details={"count": len(keys), "days": days})
    return keys


@celery_app.task(name="maintenance.purge_expired_meal_images")
def purge_expired_meal_images() -> int:
    with session_scope() as db:
        keys = purge_expired(db)
    image_service.delete_files(keys)  # after commit
    logger.info("Retention: deleted %d meal photos", len(keys))
    return len(keys)
