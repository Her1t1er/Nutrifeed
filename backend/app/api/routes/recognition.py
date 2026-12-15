"""AI predictions and the user's confirmation of the foods in a meal."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.presenters import confirmed_foods_out, recognition_out
from app.core.dependencies import DB, CurrentUser
from app.core.errors import ValidationFailed
from app.schemas.common import ERROR_RESPONSES
from app.schemas.recognition import ConfirmedFoodsOut, ConfirmRequest, RecognitionOut
from app.services import confirmation_service, meal_service

router = APIRouter(prefix="/meals", tags=["Recognition & confirmation"], responses=ERROR_RESPONSES)


@router.get("/{meal_id}/predictions", response_model=RecognitionOut)
def get_predictions(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    """The original AI suggestions (kept unchanged even after the user confirms different foods)."""
    return recognition_out(meal_service.get_for_user(db, user, meal_id), user)


def _confirm(meal_id: uuid.UUID, body: ConfirmRequest, user, db, is_update: bool):
    if body.meal_id is not None and body.meal_id != meal_id:
        raise ValidationFailed("meal_id in the body does not match the URL.")
    meal = meal_service.get_for_user(db, user, meal_id, manage=True)
    confirmation_service.confirm(db, user, meal, [f.food_id for f in body.confirmed_foods],
                                 [u.model_dump() for u in body.unsupported_foods], is_update=is_update)
    db.commit()
    return confirmed_foods_out(meal)


@router.post("/{meal_id}/confirm", response_model=ConfirmedFoodsOut)
def confirm_foods(meal_id: uuid.UUID, body: ConfirmRequest, user: CurrentUser, db: DB):
    """Confirm the foods actually in the meal: any foods from the catalogue (suggested or not), one or several.
    Foods missing from the catalogue can be reported in ``unsupported_foods``."""
    return _confirm(meal_id, body, user, db, is_update=False)


@router.get("/{meal_id}/confirmed-foods", response_model=ConfirmedFoodsOut)
def get_confirmed_foods(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    return confirmed_foods_out(meal_service.get_for_user(db, user, meal_id))


@router.put("/{meal_id}/confirmed-foods", response_model=ConfirmedFoodsOut)
def update_confirmed_foods(meal_id: uuid.UUID, body: ConfirmRequest, user: CurrentUser, db: DB):
    """Replace the confirmed food list (add/remove foods). Portions of foods that stay are kept;
    nutrition results are cleared and must be recalculated."""
    return _confirm(meal_id, body, user, db, is_update=True)
