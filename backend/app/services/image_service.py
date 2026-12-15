"""Meal photo storage. Bytes go to object storage; PostgreSQL keeps only the reference and metadata."""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import InvalidToken
from app.core.security import IMAGE, create_jwt, decode_jwt
from app.database.base import utcnow
from app.models.meal import MealImage, MealRecord
from app.models.user import User
from app.utils.file_storage import MEAL_IMAGES, get_storage
from app.utils.image_validation import ValidatedImage

logger = logging.getLogger("nutrifeed.images")


def _new_key(ext: str) -> str:
    now = utcnow()
    return f"{MEAL_IMAGES}/{now:%Y}/{now:%m}/{uuid.uuid4().hex}{ext}"


def store_meal_image(db: Session, meal: MealRecord, image: ValidatedImage, user: User) -> MealImage:
    key = _new_key(image.extension)
    get_storage().save(key, image.data, image.content_type)
    row = MealImage(meal_id=meal.id, uploaded_by_id=user.id, storage_key=key, content_type=image.content_type,
                    size_bytes=len(image.data), width=image.width, height=image.height, sha256=image.sha256,
                    perceptual_hash=image.perceptual_hash)
    try:
        db.add(row)
        db.flush()
    except Exception:
        delete_files([key])  # do not leave an orphaned file behind
        raise
    meal.image = row
    return row


def read_image(image: MealImage) -> bytes:
    return get_storage().read(image.storage_key)


def detach_image(db: Session, meal: MealRecord) -> list[str]:
    """Remove the image row; return storage keys to delete AFTER the transaction commits."""
    if meal.image is None:
        return []
    key = meal.image.storage_key
    db.delete(meal.image)
    meal.image = None
    return [key]


def delete_files(keys: list[str]) -> None:
    storage = get_storage()
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # pragma: no cover - logged for the retention job to retry
            logger.exception("Could not delete stored file %s", key)


# --- short-lived signed URLs (so <img src> works without exposing storage paths) ----------

def signed_image_path(meal: MealRecord, user: User) -> str | None:
    if meal.image is None:
        return None
    settings = get_settings()
    token = create_jwt(str(user.id), IMAGE, timedelta(minutes=settings.image_url_expire_minutes),
                       {"meal": str(meal.id)})
    return f"{settings.api_prefix}/meals/{meal.id}/image?token={token}"


def user_id_from_image_token(token: str, meal_id: uuid.UUID) -> uuid.UUID:
    payload = decode_jwt(token, IMAGE)
    if payload.get("meal") != str(meal_id):
        raise InvalidToken()
    return uuid.UUID(payload["sub"])
