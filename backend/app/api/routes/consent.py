from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.core.dependencies import DB, CurrentUser
from app.schemas.common import ERROR_RESPONSES
from app.schemas.consent import ConsentOut, ConsentRequest, ConsentTextOut
from app.services import consent_service, image_service, meal_service

router = APIRouter(tags=["Training consent"], responses=ERROR_RESPONSES)


@router.get("/consent/text", response_model=ConsentTextOut)
def consent_text(_: CurrentUser):
    """The exact wording to show before asking for permission (versioned)."""
    t = consent_service.CONSENT_TEXT
    return ConsentTextOut(version=consent_service.CONSENT_TEXT_VERSION, en=t["en"], rw=t["rw"],
                          review_status=t["review_status"])


@router.post("/meals/{meal_id}/consent", response_model=ConsentOut)
def give_or_decline_consent(meal_id: uuid.UUID, body: ConsentRequest, user: CurrentUser, db: DB):
    """Record the parent/guardian's explicit decision about using this photo for AI training.
    Declining has no effect on the meal analysis."""
    meal = meal_service.get_for_user(db, user, meal_id)
    consent_service.set_consent(db, user, meal, granted=body.granted, guardian_attested=body.guardian_attestation)
    db.commit()
    return ConsentOut(meal_id=meal.id, **consent_service.consent_summary(meal.consent))


@router.get("/meals/{meal_id}/consent", response_model=ConsentOut)
def get_consent(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    meal = meal_service.get_for_user(db, user, meal_id)
    return ConsentOut(meal_id=meal.id, **consent_service.consent_summary(meal.consent))


@router.delete("/meals/{meal_id}/consent", response_model=ConsentOut)
def withdraw_consent(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    """Withdraw permission: the training copy is deleted and excluded from all future training."""
    meal = meal_service.get_for_user(db, user, meal_id)
    consent, keys = consent_service.withdraw(db, user, meal)
    db.commit()
    image_service.delete_files(keys)
    return ConsentOut(meal_id=meal.id, **consent_service.consent_summary(consent))
