"""Training coordination. Heavy training runs in Google Colab / dedicated infrastructure; this task only
prepares the job package (spec + consent-filtered manifest) that the external trainer consumes."""

from __future__ import annotations

import logging
import uuid

from app.database.session import session_scope
from app.models.ai_model import TrainingJob
from app.models.enums import TrainingJobStatus
from app.services import model_service
from app.workers.celery_app import celery_app

logger = logging.getLogger("nutrifeed.workers")


@celery_app.task(name="model.prepare_training_job")
def prepare_training_job(job_id: str) -> str:
    jid = uuid.UUID(job_id)
    try:
        with session_scope() as db:
            return model_service.prepare_job_package(db, jid).status.value
    except Exception:
        logger.exception("Preparing training job %s failed", job_id)
        with session_scope() as db:
            job = db.get(TrainingJob, jid)
            if job:
                job.status = TrainingJobStatus.FAILED
        return TrainingJobStatus.FAILED.value
