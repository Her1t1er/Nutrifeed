"""Idempotent seeding of the food catalogue and nutrition categories. Existing rows are never overwritten,
so values edited by administrators survive re-running the seed."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content import templates
from app.models.food import FoodCategory, FoodItem, NutritionalDataSource, NutritionalInformation
from app.models.nutrition import NutritionCategory

CATALOGUE_FILE = Path(__file__).resolve().parents[1] / "seed_data" / "catalogue.json"


def seed_catalogue(db: Session, path: Path = CATALOGUE_FILE) -> dict[str, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    created = {"categories": 0, "sources": 0, "foods": 0, "nutrition": 0}

    sources: dict[str, NutritionalDataSource] = {}
    for s in data["data_sources"]:
        src = db.scalar(select(NutritionalDataSource).where(NutritionalDataSource.code == s["code"]))
        if src is None:
            src = NutritionalDataSource(**s)
            db.add(src)
            created["sources"] += 1
        sources[s["code"]] = src
    default_source = next(iter(sources.values()))

    cats: dict[str, FoodCategory] = {}
    for c in data["categories"]:
        cat = db.scalar(select(FoodCategory).where(FoodCategory.code == c["code"]))
        if cat is None:
            cat = FoodCategory(**c)
            db.add(cat)
            created["categories"] += 1
        cats[c["code"]] = cat
    db.flush()

    for f in data["foods"]:
        food = db.scalar(select(FoodItem).where(FoodItem.code == f["code"]))
        if food is None:
            food = FoodItem(code=f["code"], name_en=f["name_en"], name_rw=f.get("name_rw"),
                            description=f.get("description"), category_id=cats[f["category"]].id,
                            standard_serving_g=f.get("standard_serving_g"), serving_source_id=default_source.id,
                            density_g_per_ml=f.get("density_g_per_ml"), is_available=True)
            db.add(food)
            db.flush()
            created["foods"] += 1
        has_current = db.scalar(select(NutritionalInformation.id).where(
            NutritionalInformation.food_id == food.id, NutritionalInformation.is_current.is_(True)))
        if not has_current and f.get("per_100g"):
            db.add(NutritionalInformation(food_id=food.id, source_id=default_source.id, is_current=True,
                                          reference_quantity=100.0, reference_unit="g", **f["per_100g"]))
            created["nutrition"] += 1
    db.flush()
    return created


def seed_nutrition_categories(db: Session) -> int:
    n = 0
    for order, (code, text) in enumerate(templates()["categories"].items()):
        if db.scalar(select(NutritionCategory.id).where(NutritionCategory.code == code)):
            continue
        db.add(NutritionCategory(code=code, name_en=text["en"]["name"], name_rw=text["rw"]["name"],
                                 description_en=text["en"]["explanation"], description_rw=text["rw"]["explanation"],
                                 sort_order=order))
        n += 1
    db.flush()
    return n


def seed_all(db: Session) -> dict[str, int]:
    result = seed_catalogue(db)
    result["nutrition_categories"] = seed_nutrition_categories(db)
    return result
