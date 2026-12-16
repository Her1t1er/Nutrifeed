"""Convert ORM objects into response schemas (and render stored findings in the user's language)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.content import render_finding, templates
from app.models.child import Child
from app.models.enums import AccessLevel, PortionUnit
from app.models.food import FoodItem
from app.models.meal import MealRecord
from app.models.recognition import ConfirmedFood
from app.models.user import User
from app.services import child_service, consent_service, image_service, recognition_service, recommendation_service
from app.schemas.child import ChildAge, ChildOut
from app.schemas.food import (
    DataSourceOut, FoodCategoryOut, FoodDetailOut, FoodNutritionOut, FoodOut, HouseholdMeasureOut,
)
from app.schemas.meal import MealDetailOut, MealSummaryFoodOut, MealSummaryOut
from app.schemas.nutrition import (
    ClassificationOut, FoodContributionOut, NutritionOut, RecommendationOut, RecommendationsOut,
)
from app.schemas.recognition import (
    ConfirmedFoodOut, ConfirmedFoodsOut, PortionOut, PredictionOut, RecognitionOut,
)

NUTRIENT_UNITS = {"energy_kcal": "kcal", "protein_g": "g", "carbohydrate_g": "g", "fat_g": "g", "fibre_g": "g",
                  "iron_mg": "mg", "zinc_mg": "mg", "calcium_mg": "mg", "vitamin_a_ug_rae": "µg RAE",
                  "vitamin_c_mg": "mg"}


def child_out(db: Session, user: User, child: Child) -> ChildOut:
    months = child_service.age_in_months(child.date_of_birth)
    level = child_service.access_level(db, user, child) or AccessLevel.VIEW
    return ChildOut(id=child.id, display_name=child.display_name, date_of_birth=child.date_of_birth,
                    age=ChildAge(months=months, years=months // 12, remaining_months=months % 12),
                    gender=child.gender, notes=child.notes, is_active=child.is_active,
                    is_owner=child.owner_id == user.id, access_level=level, created_at=child.created_at,
                    updated_at=child.updated_at)


def _units(food: FoodItem) -> list[str]:
    units = [PortionUnit.GRAM.value]
    if food.standard_serving_g:
        units.append(PortionUnit.SERVING.value)
    if food.density_g_per_ml:
        units.append(PortionUnit.MILLILITRE.value)
    if food.household_measures:
        units.append(PortionUnit.HOUSEHOLD.value)
    return units


def food_out(food: FoodItem, detail: bool = False) -> FoodOut | FoodDetailOut:
    base = dict(id=food.id, code=food.code, name_en=food.name_en, name_rw=food.name_rw, description=food.description,
                category=FoodCategoryOut.model_validate(food.category), image_reference=food.image_reference,
                is_available=food.is_available, standard_serving_g=food.standard_serving_g,
                portion_units=_units(food),
                household_measures=[HouseholdMeasureOut.model_validate(m) for m in food.household_measures],
                has_nutrition_data=food.current_nutrition is not None)
    if not detail:
        return FoodOut(**base)
    info = food.current_nutrition
    nutrition = None
    if info is not None:
        nutrition = FoodNutritionOut(
            id=info.id, reference_quantity=info.reference_quantity, reference_unit=info.reference_unit,
            source=DataSourceOut.model_validate(info.source),
            **{k: getattr(info, k) for k in NUTRIENT_UNITS})
    return FoodDetailOut(**base, nutrition=nutrition)


def prediction_out(p) -> PredictionOut:
    food = p.food
    return PredictionOut(food_id=p.food_id, food_code=p.class_label,
                         food_name=(food.name_rw or food.name_en) if food else p.class_label,
                         food_name_en=food.name_en if food else None, food_name_rw=food.name_rw if food else None,
                         confidence=p.confidence, rank=p.rank, above_threshold=p.above_threshold)


def _model_label(meal: MealRecord) -> str | None:
    return meal.predictions[0].model_version_label if meal.predictions else None


def recognition_out(meal: MealRecord, user: User) -> RecognitionOut:
    return RecognitionOut(meal_id=meal.id, status=meal.status, recognition_status=meal.recognition_status,
                          requires_confirmation=meal.confirmed_at is None, model_version=_model_label(meal),
                          is_mock=meal.recognition_is_mock,
                          model_task_type=recognition_service.task_type_label(meal),
                          predictions=[prediction_out(p) for p in meal.predictions],
                          notices=recognition_service.notices_for(meal),
                          image_url=image_service.signed_image_path(meal, user))


def confirmed_food_out(cf: ConfirmedFood) -> ConfirmedFoodOut:
    p = cf.portion
    return ConfirmedFoodOut(
        id=cf.id, food_id=cf.food_id, food_code=cf.food.code, name_en=cf.food.name_en, name_rw=cf.food.name_rw,
        source=cf.source, matched_prediction_rank=cf.matched_prediction_rank,
        portion=PortionOut(id=p.id, quantity=p.quantity, unit=p.unit, household_measure_id=p.household_measure_id,
                           quantity_grams=p.quantity_grams) if p else None)


def confirmed_foods_out(meal: MealRecord) -> ConfirmedFoodsOut:
    return ConfirmedFoodsOut(meal_id=meal.id, status=meal.status, confirmed=meal.confirmed_at is not None,
                             confirmed_foods=[confirmed_food_out(cf) for cf in meal.confirmed_foods],
                             unsupported_foods=meal.unsupported_foods or [])


def nutrition_out(meal: MealRecord, lang: str) -> NutritionOut | None:
    n = meal.nutrition
    if n is None:
        return None
    per_food = [FoodContributionOut(
        food_id=c["food_id"], food_code=c["food_code"], name_en=c["names"]["en"], name_rw=c["names"].get("rw"),
        quantity=c["quantity"], unit=c["unit"], quantity_grams=c["quantity_grams"], status=c["status"],
        nutrients=c["nutrients"], data_source=c["data_source"], data_verified=c["data_verified"])
        for c in n.food_contributions]
    return NutritionOut(meal_id=meal.id, status=meal.status, is_complete=n.is_complete, units=NUTRIENT_UNITS,
                        totals={k: getattr(n, k) for k in NUTRIENT_UNITS}, per_food=per_food,
                        limitations=[render_finding("limitations", item, lang) for item in n.limitations],
                        calculated_at=n.calculated_at)


def classification_out(meal: MealRecord, lang: str) -> ClassificationOut | None:
    c = meal.classification
    if c is None:
        return None
    text = templates()["categories"][c.category.code]
    text = text.get(lang) or text["en"]
    nutrition_limits = meal.nutrition.limitations if meal.nutrition else []
    seen, limitations = set(), []
    for item in [*nutrition_limits, *c.limitations]:
        rendered = render_finding("limitations", item, lang)
        if rendered not in seen:
            seen.add(rendered)
            limitations.append(rendered)
    return ClassificationOut(meal_id=meal.id, language=lang, category=c.category.code, category_name=text["name"],
                             explanation=text["explanation"],
                             strengths=[render_finding("findings", s, lang) for s in c.strengths],
                             gaps=[render_finding("findings", g, lang) for g in c.gaps],
                             limitations=limitations, details=c.facts, rules_version=c.rules_version)


def recommendations_out(meal: MealRecord, lang: str) -> RecommendationsOut | None:
    if meal.classification is None:
        return None
    recs = [RecommendationOut(key=r.key, priority=r.priority, **recommendation_service.render(r.key, lang))
            for r in meal.recommendations]
    return RecommendationsOut(meal_id=meal.id, language=lang, recommendations=recs,
                              disclaimer=recommendation_service.DISCLAIMER.get(lang, recommendation_service.DISCLAIMER["en"]))


def meal_summary_out(meal: MealRecord, user: User) -> MealSummaryOut:
    n = meal.nutrition
    return MealSummaryOut(
        id=meal.id, child_id=meal.child_id, child_name=meal.child.display_name, meal_type=meal.meal_type,
        meal_date=meal.meal_date, status=meal.status, recognition_status=meal.recognition_status,
        child_age_months=meal.child_age_months,
        confirmed_foods=[cf.food.name_rw or cf.food.name_en for cf in meal.confirmed_foods],
        foods=[MealSummaryFoodOut(food_code=cf.food.code, name_en=cf.food.name_en, name_rw=cf.food.name_rw,
                                  quantity_grams=cf.portion.quantity_grams if cf.portion else None)
               for cf in meal.confirmed_foods],
        category=meal.classification.category.code if meal.classification else None,
        energy_kcal=n.energy_kcal if n else None,
        totals={k: getattr(n, k) for k in NUTRIENT_UNITS} if n else None,
        nutrition_complete=n.is_complete if n else None,
        has_image=meal.image is not None, image_url=image_service.signed_image_path(meal, user),
        consent_status=consent_service.consent_summary(meal.consent)["status"],
        created_at=meal.created_at)


def meal_detail_out(meal: MealRecord, user: User, lang: str) -> MealDetailOut:
    return MealDetailOut(
        id=meal.id, user_id=meal.user_id, child_id=meal.child_id, child_name=meal.child.display_name,
        meal_type=meal.meal_type, meal_date=meal.meal_date, child_age_months=meal.child_age_months,
        status=meal.status, recognition_status=meal.recognition_status, model_version=_model_label(meal),
        is_mock=meal.recognition_is_mock, image_url=image_service.signed_image_path(meal, user),
        predictions=[prediction_out(p) for p in meal.predictions], confirmed=meal.confirmed_at is not None,
        confirmed_foods=[confirmed_food_out(cf) for cf in meal.confirmed_foods],
        unsupported_foods=meal.unsupported_foods or [], nutrition=nutrition_out(meal, lang),
        classification=classification_out(meal, lang), recommendations=recommendations_out(meal, lang),
        consent=consent_service.consent_summary(meal.consent), created_at=meal.created_at,
        updated_at=meal.updated_at)
