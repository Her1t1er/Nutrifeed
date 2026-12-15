"""Orchestrates steps 6-8 of the workflow: nutrition -> classification -> recommendations.

Each step lives in its own service and only receives what it needs: the nutrition engine sees confirmed
foods and portions; classification and recommendations see the calculated facts, never AI predictions.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content import nutrition_rules
from app.database.base import utcnow
from app.models.enums import MealStatus
from app.models.meal import MealRecord
from app.models.nutrition import MealClassification, NutritionCategory, NutritionRecommendation
from app.services import classification_service, nutrition_service, recommendation_service
from app.services.classification_service import FoodFact, MealFacts


def build_facts(meal: MealRecord, result: nutrition_service.CalculationResult) -> MealFacts:
    foods = [FoodFact(cf.food.code, nutrition_service.food_names(cf.food), cf.food.category.diversity_group)
             for cf in meal.confirmed_foods]
    return MealFacts(age_months=meal.child_age_months, foods=foods, totals=result.totals,
                     portions_missing=result.portions_missing)


def run(db: Session, meal: MealRecord) -> MealRecord:
    _, result = nutrition_service.calculate(db, meal)
    facts = build_facts(meal, result)
    cls = classification_service.classify(facts)

    category = db.scalar(select(NutritionCategory).where(NutritionCategory.code == cls.category.value))
    if category is None:  # categories are seeded; create lazily if a deployment skipped seeding
        from app.services.seed_service import seed_nutrition_categories
        seed_nutrition_categories(db)
        category = db.scalar(select(NutritionCategory).where(NutritionCategory.code == cls.category.value))

    meal.classification = None
    meal.recommendations.clear()
    db.flush()
    meal.classification = MealClassification(category_id=category.id, strengths=cls.strengths, gaps=cls.gaps,
                                             limitations=cls.limitations, facts=cls.facts,
                                             rules_version=nutrition_rules()["version"])
    version = recommendation_service.templates_version()
    for order, (key, priority) in enumerate(recommendation_service.recommend(facts, cls)):
        meal.recommendations.append(NutritionRecommendation(key=key, priority=priority, sort_order=order,
                                                            templates_version=version))
    if result.portions_missing:
        meal.status = MealStatus.AWAITING_PORTIONS
        meal.analysis_completed_at = None
    else:
        meal.status = MealStatus.COMPLETED
        meal.analysis_completed_at = utcnow()
    db.flush()
    return meal
