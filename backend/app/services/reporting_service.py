"""Reports for children (meal-level estimates) and aggregated platform statistics for administrators.

Every report is built from the meals that were recorded and analysed. They are not a child's full daily
intake, and the responses say so explicitly.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import accessible_child_ids_query, get_child_for_user
from app.models.ai_model import DatasetVersion, ModelVersion
from app.models.child import Child
from app.models.consent import ImageConsent, TrainingExample
from app.models.enums import ConfirmationSource, ConsentStatus, MealStatus, UserRole
from app.models.food import FoodItem
from app.models.meal import MealRecord
from app.models.nutrition import MealClassification, NutritionCategory
from app.models.recognition import ConfirmedFood, RecognitionPrediction
from app.models.user import User
from app.services.child_service import age_in_months

REPORT_NUTRIENTS = ("energy_kcal", "protein_g", "carbohydrate_g", "fat_g", "fibre_g", "iron_mg",
                    "vitamin_a_ug_rae", "vitamin_c_mg", "calcium_mg", "zinc_mg")

DISCLAIMER = {
    "en": "Figures are estimates for the meals that were recorded and analysed. They are not the child's total "
          "daily intake and do not describe the child's nutritional status or growth.",
    "rw": "Iyi mibare ni igereranya ry'amafunguro yanditswe agasesengurwa gusa. Si ibyo umwana yariye byose ku "
          "munsi, kandi ntigaragaza uko imirire cyangwa imikurire y'umwana bimeze.",
}


def _range(stmt, date_from: date | None, date_to: date | None):
    if date_from:
        stmt = stmt.where(MealRecord.meal_date >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        stmt = stmt.where(MealRecord.meal_date < datetime.combine(date_to + timedelta(days=1), time.min, timezone.utc))
    return stmt


def _meals(db: Session, child_ids, date_from=None, date_to=None) -> list[MealRecord]:
    stmt = _range(select(MealRecord).where(MealRecord.child_id.in_(child_ids)), date_from, date_to)
    return list(db.scalars(stmt.options(selectinload(MealRecord.confirmed_foods), selectinload(MealRecord.nutrition),
                                        selectinload(MealRecord.classification))
                           .order_by(MealRecord.meal_date)).all())


def _food_name(food: FoodItem) -> dict[str, str]:
    return {"food_id": str(food.id), "code": food.code, "name_en": food.name_en, "name_rw": food.name_rw}


def _aggregate(meals: list[MealRecord]) -> dict[str, Any]:
    with_nutrition = [m for m in meals if m.nutrition is not None]
    foods = Counter()
    food_obj: dict[uuid.UUID, FoodItem] = {}
    for m in meals:
        for cf in m.confirmed_foods:
            foods[cf.food_id] += 1
            food_obj[cf.food_id] = cf.food
    categories = Counter(m.classification.category.code for m in meals if m.classification)
    averages = {}
    for n in REPORT_NUTRIENTS:
        vals = [getattr(m.nutrition, n) for m in with_nutrition if getattr(m.nutrition, n) is not None]
        averages[n] = round(sum(vals) / len(vals), 1) if vals else None
    return {
        "meals_recorded": len(meals),
        "meals_by_status": dict(Counter(m.status.value for m in meals)),
        "meals_with_nutrition": len(with_nutrition),
        "meals_with_complete_nutrition": sum(1 for m in with_nutrition if m.nutrition.is_complete),
        "frequent_foods": [{**_food_name(food_obj[fid]), "count": c} for fid, c in foods.most_common(10)],
        "category_distribution": dict(categories),
        "average_per_meal_estimate": averages,
    }


def child_report(db: Session, user: User, child_id: uuid.UUID, date_from: date | None,
                 date_to: date | None) -> dict[str, Any]:
    child = get_child_for_user(db, user, child_id)
    meals = _meals(db, [child.id], date_from, date_to)
    recent = sorted(meals, key=lambda m: m.meal_date, reverse=True)[:10]
    return {
        "child": {"id": child.id, "display_name": child.display_name,
                  "age_months": age_in_months(child.date_of_birth)},
        "period": {"from": date_from, "to": date_to},
        **_aggregate(meals),
        "recent_meals": [{
            "meal_id": m.id, "meal_date": m.meal_date, "meal_type": m.meal_type.value, "status": m.status.value,
            "foods": [cf.food.name_rw or cf.food.name_en for cf in m.confirmed_foods],
            "category": m.classification.category.code if m.classification else None,
            "energy_kcal": m.nutrition.energy_kcal if m.nutrition else None,
            "nutrition_complete": m.nutrition.is_complete if m.nutrition else None,
        } for m in recent],
        "disclaimer": DISCLAIMER,
    }


def child_trends(db: Session, user: User, child_id: uuid.UUID, period: str, date_from: date | None,
                 date_to: date | None) -> dict[str, Any]:
    child = get_child_for_user(db, user, child_id)
    date_to = date_to or date.today()
    date_from = date_from or date_to - timedelta(days=90)
    meals = [m for m in _meals(db, [child.id], date_from, date_to) if m.nutrition is not None]
    buckets: dict[date, list[MealRecord]] = defaultdict(list)
    for m in meals:
        d = m.meal_date.date()
        buckets[d - timedelta(days=d.weekday()) if period == "week" else d].append(m)
    points = []
    for start in sorted(buckets):
        ms = buckets[start]
        point: dict[str, Any] = {"period_start": start, "meals_analysed": len(ms),
                                 "meals_with_complete_nutrition": sum(1 for m in ms if m.nutrition.is_complete),
                                 "categories": dict(Counter(m.classification.category.code
                                                            for m in ms if m.classification))}
        for n in REPORT_NUTRIENTS:
            vals = [getattr(m.nutrition, n) for m in ms if getattr(m.nutrition, n) is not None]
            point[f"avg_{n}_per_meal"] = round(sum(vals) / len(vals), 1) if vals else None
        points.append(point)
    return {"child_id": child.id, "period": period, "from": date_from, "to": date_to, "points": points,
            "disclaimer": DISCLAIMER}


def user_summary(db: Session, user: User) -> dict[str, Any]:
    child_ids = list(db.scalars(accessible_child_ids_query(user)).all())
    meals = _meals(db, child_ids) if child_ids else []
    return {"scope": "user", "children": len(child_ids), **_aggregate(meals),
            "meals_awaiting_confirmation": sum(1 for m in meals if m.status in (
                MealStatus.AWAITING_CONFIRMATION, MealStatus.FAILED)),
            "meals_awaiting_portions": sum(1 for m in meals if m.status == MealStatus.AWAITING_PORTIONS),
            "disclaimer": DISCLAIMER}


def admin_summary(db: Session) -> dict[str, Any]:
    """Aggregated statistics only: no child names, photos or individual records."""
    users = dict(db.execute(select(User.role, func.count()).where(User.is_active.is_(True))
                            .group_by(User.role)).all())
    meals_by_status = dict(db.execute(select(MealRecord.status, func.count()).group_by(MealRecord.status)).all())
    top_foods = db.execute(select(FoodItem.code, FoodItem.name_en, func.count(ConfirmedFood.id))
                           .join(ConfirmedFood, ConfirmedFood.food_id == FoodItem.id)
                           .group_by(FoodItem.code, FoodItem.name_en)
                           .order_by(func.count(ConfirmedFood.id).desc()).limit(10)).all()
    categories = dict(db.execute(select(NutritionCategory.code, func.count(MealClassification.id))
                                 .join(MealClassification, MealClassification.category_id == NutritionCategory.id)
                                 .group_by(NutritionCategory.code)).all())
    consents = dict(db.execute(select(ImageConsent.status, func.count()).group_by(ImageConsent.status)).all())
    examples = dict(db.execute(select(TrainingExample.status, func.count()).group_by(TrainingExample.status)).all())
    versions = db.scalars(select(DatasetVersion).order_by(DatasetVersion.created_at)).all()
    return {
        "scope": "platform",
        "users_by_role": {r.value: users.get(r, 0) for r in UserRole},
        "registered_users": sum(users.values()),
        "child_profiles": db.scalar(select(func.count(Child.id)).where(Child.is_active.is_(True))) or 0,
        "meal_analyses": sum(meals_by_status.values()),
        "meals_by_status": {k.value: v for k, v in meals_by_status.items()},
        "most_confirmed_foods": [{"code": c, "name_en": n, "count": k} for c, n, k in top_foods],
        "category_distribution": categories,
        "recognition_corrections": correction_patterns(db),
        "training_consents": {s.value: consents.get(s, 0) for s in ConsentStatus},
        "training_examples": {k.value: v for k, v in examples.items()},
        "dataset_growth": [{"version": v.version, "status": v.status.value, "created_at": v.created_at,
                            "examples": (v.counts or {}).get("total")} for v in versions],
        "model_performance": model_performance(db),
    }


def correction_patterns(db: Session) -> dict[str, Any]:
    """How often users accepted the AI's suggestions vs. corrected them (real model predictions only)."""
    meals = db.scalars(select(MealRecord).where(MealRecord.confirmed_at.is_not(None),
                                                MealRecord.recognition_is_mock.is_(False))
                       .options(selectinload(MealRecord.predictions), selectinload(MealRecord.confirmed_foods))).all()
    stats = Counter()
    rejected = Counter()
    missed = Counter()
    for m in meals:
        if not m.predictions:
            stats["no_ai_suggestions"] += 1
            continue
        confirmed = {cf.food_id for cf in m.confirmed_foods}
        top1 = m.predictions[0].food_id
        if top1 in confirmed:
            stats["top1_confirmed"] += 1
        elif confirmed & {p.food_id for p in m.predictions}:
            stats["other_suggestion_confirmed"] += 1
        else:
            stats["no_suggestion_confirmed"] += 1
        for p in m.predictions:
            if p.food_id not in confirmed and p.prediction_type.value == "top_k" and p.rank == 1:
                rejected[p.class_label] += 1
        for cf in m.confirmed_foods:
            if cf.source == ConfirmationSource.CATALOGUE:
                missed[cf.food.code] += 1
    total = sum(v for k, v in stats.items() if k != "no_ai_suggestions")
    return {"meals_with_ai_suggestions": total, **stats,
            "top1_acceptance_rate": round(stats["top1_confirmed"] / total, 3) if total else None,
            "top1_suggestions_rejected_by_label": dict(rejected.most_common()),
            "foods_added_from_catalogue": dict(missed.most_common())}


def model_performance(db: Session) -> list[dict[str, Any]]:
    out = []
    for m in db.scalars(select(ModelVersion).order_by(ModelVersion.created_at)).all():
        latest = m.evaluations[-1] if m.evaluations else None
        meal_ids = select(RecognitionPrediction.meal_id).where(
            RecognitionPrediction.model_version_id == m.id, RecognitionPrediction.rank == 1)
        n = db.scalar(select(func.count()).select_from(meal_ids.subquery())) or 0
        accepted = db.scalar(select(func.count(RecognitionPrediction.id)).join(
            ConfirmedFood, (ConfirmedFood.meal_id == RecognitionPrediction.meal_id)
            & (ConfirmedFood.food_id == RecognitionPrediction.food_id))
            .where(RecognitionPrediction.model_version_id == m.id, RecognitionPrediction.rank == 1)) or 0
        out.append({"model_version_id": m.id, "version": m.version, "status": m.status.value,
                    "is_active": m.is_active, "evaluation": latest.metrics if latest else None,
                    "evaluation_passed": latest.passed if latest else None,
                    "live_predictions": n,
                    "live_top1_acceptance_rate": round(accepted / n, 3) if n else None})
    return out
