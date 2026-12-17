"""Meal records: creation from an uploaded photo, retrieval, filtering, photo replacement and deletion."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFound, ValidationFailed
from app.core.permissions import accessible_child_ids_query, get_child_for_user
from app.database.base import ensure_utc, utcnow
from app.models.child import Child
from app.models.enums import MealStatus, MealType, RecognitionStatus
from app.models.meal import MealRecord
from app.models.recognition import ConfirmedFood
from app.models.user import User
from app.services import audit_service, consent_service, image_service, recognition_service
from app.services.child_service import age_in_months
from app.utils.image_validation import validate_and_sanitize


def analyze_upload(db: Session, user: User, *, child_id: uuid.UUID, meal_type: MealType,
                   meal_date: datetime | None, data: bytes, filename: str | None,
                   content_type: str | None,
                   client_scores: recognition_service.ClientScores | None = None) -> MealRecord:
    """Validate + store the photo, create the meal record and run AI recognition (steps 2-3 of the workflow)."""
    child = get_child_for_user(db, user, child_id, manage=True)
    image = validate_and_sanitize(data, filename, content_type)  # raises before anything is stored
    when = _check_meal_date(meal_date, child)
    meal = MealRecord(user_id=user.id, child_id=child.id, meal_type=meal_type, meal_date=when,
                      child_age_months=age_in_months(child.date_of_birth, when.date()),
                      status=MealStatus.UPLOADED, recognition_status=RecognitionStatus.PENDING, unsupported_foods=[])
    db.add(meal)
    db.flush()
    image_service.store_meal_image(db, meal, image, user)
    recognition_service.run_recognition(db, meal, image.data, client_scores)
    return meal


def _check_meal_date(meal_date: datetime | None, child: Child) -> datetime:
    when = ensure_utc(meal_date) if meal_date else utcnow()
    if when > utcnow() + timedelta(minutes=10):
        raise ValidationFailed("The meal date cannot be in the future.", code="INVALID_MEAL_DATE")
    if when.date() < child.date_of_birth:
        raise ValidationFailed("The meal date is before the child's date of birth.", code="INVALID_MEAL_DATE")
    return when


def get_for_user(db: Session, user: User, meal_id: uuid.UUID, *, manage: bool = False) -> MealRecord:
    """Load a meal the user may access (404 for missing *and* unauthorized meals)."""
    meal = db.get(MealRecord, meal_id)
    if meal is None:
        raise NotFound("Meal record not found.", code="MEAL_NOT_FOUND")
    try:
        get_child_for_user(db, user, meal.child_id, manage=manage)
    except NotFound as exc:
        raise NotFound("Meal record not found.", code="MEAL_NOT_FOUND") from exc
    return meal


def list_for_user(db: Session, user: User, *, child_id: uuid.UUID | None, date_from: date | None,
                  date_to: date | None, status: MealStatus | None, limit: int, offset: int):
    stmt = select(MealRecord).where(MealRecord.child_id.in_(accessible_child_ids_query(user)))
    if child_id:
        get_child_for_user(db, user, child_id)
        stmt = stmt.where(MealRecord.child_id == child_id)
    if date_from:
        stmt = stmt.where(MealRecord.meal_date >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        stmt = stmt.where(MealRecord.meal_date < datetime.combine(date_to + timedelta(days=1), time.min, timezone.utc))
    if status:
        stmt = stmt.where(MealRecord.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.options(selectinload(MealRecord.confirmed_foods).selectinload(ConfirmedFood.portion),
                                   selectinload(MealRecord.child), selectinload(MealRecord.image),
                                   selectinload(MealRecord.nutrition), selectinload(MealRecord.classification),
                                   selectinload(MealRecord.consent))
                      .order_by(MealRecord.meal_date.desc(), MealRecord.id).limit(limit).offset(offset)).all()
    return list(rows), total


def replace_image(db: Session, user: User, meal_id: uuid.UUID, *, data: bytes, filename: str | None,
                  content_type: str | None, client_scores: recognition_service.ClientScores | None = None,
                  ) -> tuple[MealRecord, list[str]]:
    """Replace the photo: re-runs recognition and resets confirmations (they described the old photo).
    Any training consent given for the old photo is withdrawn."""
    meal = get_for_user(db, user, meal_id, manage=True)
    image = validate_and_sanitize(data, filename, content_type)
    keys = consent_service.withdraw_for_meal(db, meal, user, reason="photo_replaced")
    keys += image_service.detach_image(db, meal)
    db.flush()
    reset_confirmation(meal)
    image_service.store_meal_image(db, meal, image, user)
    recognition_service.run_recognition(db, meal, image.data, client_scores)
    return meal, keys


def delete_image(db: Session, user: User, meal_id: uuid.UUID) -> list[str]:
    """Delete only the photo. The confirmed foods and nutrition results are kept."""
    meal = get_for_user(db, user, meal_id, manage=True)
    if meal.image is None:
        raise NotFound("This meal has no photo.", code="IMAGE_NOT_FOUND")
    keys = consent_service.withdraw_for_meal(db, meal, user, reason="photo_deleted")
    keys += image_service.detach_image(db, meal)
    audit_service.record(db, user, "meal.image_delete", "meal", meal.id)
    return keys


def delete_meal(db: Session, user: User, meal_id: uuid.UUID) -> list[str]:
    meal = get_for_user(db, user, meal_id, manage=True)
    keys = _delete(db, user, meal)
    audit_service.record(db, user, "meal.delete", "meal", meal_id)
    return keys


def delete_all_for_child(db: Session, user: User, child: Child) -> list[str]:
    keys: list[str] = []
    for meal in db.scalars(select(MealRecord).where(MealRecord.child_id == child.id)).all():
        keys += _delete(db, user, meal)
    db.flush()
    return keys


def _delete(db: Session, user: User, meal: MealRecord) -> list[str]:
    keys = consent_service.withdraw_for_meal(db, meal, user, reason="meal_deleted")
    keys += image_service.detach_image(db, meal)
    db.delete(meal)
    return keys


def reset_confirmation(meal: MealRecord) -> None:
    meal.confirmed_foods.clear()
    meal.unsupported_foods = []
    meal.confirmed_at = None
    meal.confirmed_by_id = None
    reset_analysis(meal)


def reset_analysis(meal: MealRecord) -> None:
    """Drop results derived from confirmations/portions after they change."""
    meal.nutrition = None
    meal.classification = None
    meal.recommendations.clear()
    meal.analysis_completed_at = None
    if meal.status == MealStatus.COMPLETED:
        meal.status = MealStatus.AWAITING_PORTIONS
