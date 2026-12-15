"""Portion sizes and the nutrition calculation engine.

Only user-confirmed foods with user-provided portions are used. Nothing is inferred from the photo:
if a portion or composition value is missing, the result is marked incomplete and the gap is listed.

    contribution = (portion grams / reference quantity) x nutrient value per reference quantity
    meal total   = sum of contributions
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models.enums import MealStatus, PortionUnit
from app.models.food import NUTRIENT_FIELDS, FoodItem, HouseholdMeasure
from app.models.meal import MealRecord
from app.models.nutrition import MealNutrition
from app.models.recognition import ConfirmedFood, FoodPortion
from app.models.user import User
from app.services.meal_service import reset_analysis

MAX_PORTION_GRAMS = 3000.0


def food_names(food: FoodItem) -> dict[str, str]:
    return {"en": food.name_en, "rw": food.name_rw or food.name_en}


# --- portions ----------------------------------------------------------------------------

def to_grams(db: Session, food: FoodItem, quantity: float, unit: PortionUnit,
             household_measure_id: uuid.UUID | None) -> tuple[float, HouseholdMeasure | None]:
    if quantity <= 0:
        raise ValidationFailed("The quantity must be greater than zero.")
    measure = None
    if unit == PortionUnit.GRAM:
        grams = quantity
    elif unit == PortionUnit.MILLILITRE:
        if not food.density_g_per_ml:
            raise ValidationFailed(f"Millilitres cannot be used for {food.name_en}; enter grams or servings.",
                                   code="UNIT_NOT_SUPPORTED")
        grams = quantity * food.density_g_per_ml
    elif unit == PortionUnit.SERVING:
        if not food.standard_serving_g:
            raise ValidationFailed(f"No standard serving size is defined for {food.name_en}; enter grams.",
                                   code="UNIT_NOT_SUPPORTED")
        grams = quantity * food.standard_serving_g
    else:
        measure = db.get(HouseholdMeasure, household_measure_id) if household_measure_id else None
        if measure is None or measure.food_id != food.id:
            raise ValidationFailed("Choose a household measure defined for this food.", code="UNIT_NOT_SUPPORTED")
        grams = quantity * measure.grams
    if grams > MAX_PORTION_GRAMS:
        raise ValidationFailed("This portion is too large to be one child's meal. Please check the quantity.")
    return round(grams, 2), measure


def _require_confirmed(meal: MealRecord) -> None:
    if meal.confirmed_at is None or meal.status not in (MealStatus.AWAITING_PORTIONS, MealStatus.COMPLETED):
        raise Conflict("Confirm the foods in this meal first.", code="FOODS_NOT_CONFIRMED")


def set_portions(db: Session, user: User, meal: MealRecord, items: list[dict[str, Any]]) -> list[FoodPortion]:
    _require_confirmed(meal)
    by_food = {cf.food_id: cf for cf in meal.confirmed_foods}
    seen: set[uuid.UUID] = set()
    for item in items:
        fid = item["food_id"]
        if fid in seen:
            raise ValidationFailed("Each food can only appear once.")
        seen.add(fid)
        if fid not in by_food:
            raise ValidationFailed("Portions can only be given for confirmed foods.", code="FOOD_NOT_CONFIRMED",
                                   details={"food_id": str(fid)})
    result = []
    for item in items:
        result.append(_upsert(db, user, by_food[item["food_id"]], item["quantity"], item["unit"],
                              item.get("household_measure_id")))
    reset_analysis(meal)
    db.flush()
    return result


def update_portion(db: Session, user: User, meal: MealRecord, portion_id: uuid.UUID, quantity: float,
                   unit: PortionUnit, household_measure_id: uuid.UUID | None) -> FoodPortion:
    _require_confirmed(meal)
    cf = next((c for c in meal.confirmed_foods if c.portion and c.portion.id == portion_id), None)
    if cf is None:
        raise NotFound("Portion not found for this meal.", code="PORTION_NOT_FOUND")
    portion = _upsert(db, user, cf, quantity, unit, household_measure_id)
    reset_analysis(meal)
    db.flush()
    return portion


def _upsert(db: Session, user: User, cf: ConfirmedFood, quantity: float, unit: PortionUnit,
            household_measure_id: uuid.UUID | None) -> FoodPortion:
    grams, measure = to_grams(db, cf.food, quantity, unit, household_measure_id)
    if cf.portion is None:
        cf.portion = FoodPortion(quantity=quantity, unit=unit, quantity_grams=grams, entered_by_id=user.id,
                                 household_measure_id=measure.id if measure else None)
    else:
        p = cf.portion
        p.quantity, p.unit, p.quantity_grams, p.entered_by_id = quantity, unit, grams, user.id
        p.household_measure_id = measure.id if measure else None
    return cf.portion


# --- calculation -------------------------------------------------------------------------

@dataclass
class CalculationResult:
    totals: dict[str, float | None]
    contributions: list[dict[str, Any]]
    limitations: list[dict[str, Any]]
    is_complete: bool
    portions_missing: bool


def _round(field: str, value: float) -> float:
    return round(value) if field == "energy_kcal" else round(value, 2)


def compute(meal: MealRecord) -> CalculationResult:
    """Pure calculation over the meal's confirmed foods (no database writes)."""
    totals: dict[str, float | None] = {f: None for f in NUTRIENT_FIELDS}
    partial: set[str] = set()
    contributions, missing_portion, missing_comp = [], [], []
    unverified = False

    for cf in meal.confirmed_foods:
        food, portion = cf.food, cf.portion
        info = food.current_nutrition
        entry: dict[str, Any] = {
            "food_id": str(food.id), "food_code": food.code, "names": food_names(food),
            "quantity": portion.quantity if portion else None, "unit": portion.unit.value if portion else None,
            "quantity_grams": portion.quantity_grams if portion else None, "nutrients": None,
            "nutritional_information_id": str(info.id) if info else None,
            "data_source": info.source.name if info else None,
            "data_verified": (info.source.verification_status == "verified") if info else None,
        }
        if portion is None:
            entry["status"] = "missing_portion"
            missing_portion.append(food_names(food))
        elif info is None or info.reference_unit != "g":
            entry["status"] = "missing_composition"
            missing_comp.append(food_names(food))
        else:
            entry["status"] = "calculated"
            unverified |= info.source.verification_status != "verified"
            factor = portion.quantity_grams / info.reference_quantity
            nutrients = {}
            for f in NUTRIENT_FIELDS:
                value = getattr(info, f)
                if value is None:
                    nutrients[f] = None
                    partial.add(f)
                    continue
                nutrients[f] = _round(f, factor * value)
                totals[f] = (totals[f] or 0.0) + factor * value
            entry["nutrients"] = nutrients
        contributions.append(entry)

    totals = {f: (_round(f, v) if v is not None else None) for f, v in totals.items()}
    limitations: list[dict[str, Any]] = [{"key": "estimate_only"}]
    if missing_portion:
        limitations.append({"key": "portions_missing", "params": {"foods": missing_portion}})
    if missing_comp:
        limitations.append({"key": "composition_missing", "params": {"foods": missing_comp}})
    if partial:
        limitations.append({"key": "nutrient_partial",
                            "params": {"nutrients": [f for f in NUTRIENT_FIELDS if f in partial]}})
    if meal.unsupported_foods:
        limitations.append({"key": "unsupported_foods",
                            "params": {"foods": [u["name"] for u in meal.unsupported_foods]}})
    if unverified:
        limitations.append({"key": "unverified_data"})
    complete = not (missing_portion or missing_comp or partial or meal.unsupported_foods)
    return CalculationResult(totals, contributions, limitations, complete, bool(missing_portion))


def calculate(db: Session, meal: MealRecord) -> tuple[MealNutrition, CalculationResult]:
    _require_confirmed(meal)
    if not meal.confirmed_foods:
        raise Conflict("Confirm the foods in this meal first.", code="FOODS_NOT_CONFIRMED")
    result = compute(meal)
    if not any(c["status"] == "calculated" for c in result.contributions):
        missing = [c["names"]["en"] for c in result.contributions if c["status"] == "missing_portion"]
        if missing:
            raise ValidationFailed("Enter how much of each food the child ate before calculating nutrition.",
                                   code="PORTIONS_REQUIRED", details={"foods_missing_portions": missing})
        raise ValidationFailed("Nutrition reference data is not available for the confirmed foods.",
                               code="NUTRITION_DATA_MISSING")
    meal.nutrition = None
    db.flush()
    meal.nutrition = MealNutrition(**result.totals, is_complete=result.is_complete,
                                   food_contributions=result.contributions, limitations=result.limitations)
    db.flush()
    return meal.nutrition, result
