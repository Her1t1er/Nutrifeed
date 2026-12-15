"""Portions and nutrition analysis (calculation + classification)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.presenters import classification_out, confirmed_food_out, meal_detail_out, nutrition_out
from app.api.routes.meals import lang_for
from app.core.dependencies import DB, CurrentUser
from app.core.errors import Conflict
from app.models.enums import Language
from app.schemas.common import ERROR_RESPONSES
from app.schemas.meal import MealDetailOut
from app.schemas.nutrition import ClassificationOut, NutritionOut
from app.schemas.recognition import ConfirmedFoodOut, PortionsRequest, PortionUpdate
from app.services import analysis_service, meal_service, nutrition_service

router = APIRouter(prefix="/meals", tags=["Portions & nutrition"], responses=ERROR_RESPONSES)


@router.post("/{meal_id}/portions", response_model=list[ConfirmedFoodOut])
def set_portions(meal_id: uuid.UUID, body: PortionsRequest, user: CurrentUser, db: DB):
    """Enter how much of each confirmed food the child ate (g, ml, standard servings or household measures)."""
    meal = meal_service.get_for_user(db, user, meal_id, manage=True)
    nutrition_service.set_portions(db, user, meal, [p.model_dump() for p in body.portions])
    db.commit()
    return [confirmed_food_out(cf) for cf in meal.confirmed_foods]


@router.put("/{meal_id}/portions/{portion_id}", response_model=ConfirmedFoodOut)
def update_portion(meal_id: uuid.UUID, portion_id: uuid.UUID, body: PortionUpdate, user: CurrentUser, db: DB):
    meal = meal_service.get_for_user(db, user, meal_id, manage=True)
    portion = nutrition_service.update_portion(db, user, meal, portion_id, body.quantity, body.unit,
                                               body.household_measure_id)
    db.commit()
    return confirmed_food_out(portion.confirmed_food)


@router.post("/{meal_id}/nutrition/calculate", response_model=MealDetailOut)
def calculate_nutrition(meal_id: uuid.UUID, user: CurrentUser, db: DB, lang: Language | None = None):
    """Calculate estimated nutrients from the CONFIRMED foods and their portions, then classify the meal and
    generate recommendations. Returns the updated meal record."""
    meal = meal_service.get_for_user(db, user, meal_id, manage=True)
    analysis_service.run(db, meal)
    db.commit()
    return meal_detail_out(meal, user, lang_for(user, lang))


@router.get("/{meal_id}/nutrition", response_model=NutritionOut)
def get_nutrition(meal_id: uuid.UUID, user: CurrentUser, db: DB, lang: Language | None = None):
    meal = meal_service.get_for_user(db, user, meal_id)
    out = nutrition_out(meal, lang_for(user, lang))
    if out is None:
        raise Conflict("Nutrition has not been calculated for this meal yet.", code="NUTRITION_NOT_CALCULATED")
    return out


@router.get("/{meal_id}/classification", response_model=ClassificationOut)
def get_classification(meal_id: uuid.UUID, user: CurrentUser, db: DB, lang: Language | None = None):
    meal = meal_service.get_for_user(db, user, meal_id)
    out = classification_out(meal, lang_for(user, lang))
    if out is None:
        raise Conflict("This meal has not been analysed yet.", code="NUTRITION_NOT_CALCULATED")
    return out
