"""Human-in-the-loop confirmation of the foods in a meal.

Rules enforced here:
* any available catalogue food can be confirmed, not only the AI's suggestions;
* several foods can be confirmed for one meal;
* foods that are not in the catalogue can be reported (they are excluded from calculations);
* AI predictions are kept unchanged in their own table; only confirmed foods feed nutrition analysis.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import Conflict, ValidationFailed
from app.database.base import utcnow
from app.models.enums import ConfirmationSource, MealStatus
from app.models.meal import MealRecord
from app.models.recognition import ConfirmedFood
from app.models.user import User
from app.services import consent_service, food_service
from app.services.meal_service import reset_analysis

NOT_YET_CONFIRMABLE = {MealStatus.UPLOADED, MealStatus.PROCESSING}


def confirm(db: Session, user: User, meal: MealRecord, food_ids: list[uuid.UUID],
            unsupported_foods: list[dict[str, Any]], *, is_update: bool) -> MealRecord:
    if meal.status in NOT_YET_CONFIRMABLE:
        raise Conflict("Food recognition is still running for this meal.", code="RECOGNITION_IN_PROGRESS")
    already = meal.confirmed_at is not None
    if already and not is_update:
        raise Conflict("The foods for this meal are already confirmed. Use PUT /confirmed-foods to change them.",
                       code="ALREADY_CONFIRMED")
    if is_update and not already:
        raise Conflict("The foods for this meal have not been confirmed yet.", code="FOODS_NOT_CONFIRMED")

    unique_ids = list(dict.fromkeys(food_ids))
    if not unique_ids:
        raise ValidationFailed("Select at least one food from the catalogue.", code="NO_FOODS_SELECTED")
    foods = food_service.foods_by_ids(db, unique_ids)
    unknown = [str(fid) for fid in unique_ids if fid not in foods]
    unavailable = [str(fid) for fid in unique_ids if fid in foods and not foods[fid].is_available]
    if unknown or unavailable:
        raise ValidationFailed("Some selected foods are not in the supported food catalogue.",
                               code="FOOD_NOT_IN_CATALOGUE",
                               details={"unknown_food_ids": unknown, "unavailable_food_ids": unavailable})

    suggested = {p.food_id: p.rank for p in meal.predictions if p.food_id}
    existing = {cf.food_id: cf for cf in meal.confirmed_foods}
    for fid, cf in list(existing.items()):
        if fid not in foods:
            meal.confirmed_foods.remove(cf)  # removed by the user (portion goes with it)
    for fid in unique_ids:
        if fid not in existing:
            meal.confirmed_foods.append(ConfirmedFood(
                food_id=fid, confirmed_by_id=user.id,
                source=ConfirmationSource.AI_SUGGESTION if fid in suggested else ConfirmationSource.CATALOGUE,
                matched_prediction_rank=suggested.get(fid)))

    meal.unsupported_foods = [{"name": u["name"].strip(), "note": (u.get("note") or "").strip() or None}
                              for u in unsupported_foods]
    meal.confirmed_at = utcnow()
    meal.confirmed_by_id = user.id
    reset_analysis(meal)
    meal.status = MealStatus.AWAITING_PORTIONS
    db.flush()
    consent_service.sync_labels(db, meal)
    return meal
