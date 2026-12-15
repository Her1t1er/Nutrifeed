from __future__ import annotations

import logging
import uuid

from app.database.base import utcnow
from app.database.session import session_scope
from app.models.ai_model import DatasetVersion
from app.models.enums import DatasetVersionStatus
from app.services import dataset_service
from app.workers.celery_app import celery_app

logger = logging.getLogger("nutrifeed.workers")


@celery_app.task(name="dataset.build_version")
def build_dataset_version(dataset_version_id: str) -> str:
    vid = uuid.UUID(dataset_version_id)
    try:
        with session_scope() as db:
            dv = dataset_service.build_version(db, vid)
            return dv.status.value
    except Exception as exc:
        logger.exception("Dataset version %s failed", dataset_version_id)
        with session_scope() as db:
            dv = db.get(DatasetVersion, vid)
            if dv:
                dv.status, dv.error_message, dv.completed_at = DatasetVersionStatus.FAILED, \
                    f"{exc.__class__.__name__}", utcnow()
        return DatasetVersionStatus.FAILED.value


@celery_app.task(name="dataset.review_pending")
def review_pending_examples() -> dict:
    with session_scope() as db:
        return dataset_service.review_pending(db)
