from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.presenters import recommendations_out
from app.api.routes.meals import lang_for
from app.core.dependencies import DB, CurrentUser
from app.core.errors import Conflict
from app.models.enums import Language
from app.schemas.common import ERROR_RESPONSES
from app.schemas.nutrition import RecommendationsOut
from app.services import meal_service

router = APIRouter(prefix="/meals", tags=["Recommendations"], responses=ERROR_RESPONSES)


@router.get("/{meal_id}/recommendations", response_model=RecommendationsOut)
def get_recommendations(meal_id: uuid.UUID, user: CurrentUser, db: DB, lang: Language | None = None):
    """Simple suggestions in English (``en``) or Kinyarwanda (``rw``); defaults to the user's language."""
    meal = meal_service.get_for_user(db, user, meal_id)
    out = recommendations_out(meal, lang_for(user, lang))
    if out is None:
        raise Conflict("This meal has not been analysed yet.", code="NUTRITION_NOT_CALCULATED")
    return out
