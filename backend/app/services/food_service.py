"""Food catalogue: the central list of supported foods, categories and composition data."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models.food import (
    FoodCategory, FoodItem, HouseholdMeasure, NutritionalDataSource, NutritionalInformation,
)
from app.models.user import User
from app.services import audit_service


def list_categories(db: Session) -> list[FoodCategory]:
    return list(db.scalars(select(FoodCategory).order_by(FoodCategory.sort_order, FoodCategory.code)).all())


def list_foods(db: Session, *, category: str | None = None, q: str | None = None,
               include_unavailable: bool = False) -> list[FoodItem]:
    stmt = select(FoodItem).options(selectinload(FoodItem.household_measures)).join(FoodItem.category)
    if not include_unavailable:
        stmt = stmt.where(FoodItem.is_available.is_(True))
    if category:
        stmt = stmt.where(FoodCategory.code == category)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(FoodItem.name_en).like(like), func.lower(FoodItem.name_rw).like(like),
                              FoodItem.code.like(like)))
    return list(db.scalars(stmt.order_by(FoodCategory.sort_order, FoodItem.name_rw, FoodItem.code)).unique().all())


def get_food(db: Session, food_id: uuid.UUID) -> FoodItem:
    food = db.get(FoodItem, food_id)
    if food is None:
        raise NotFound("Food not found in the catalogue.", code="FOOD_NOT_FOUND")
    return food


def foods_by_ids(db: Session, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, FoodItem]:
    ids = set(ids)
    rows = db.scalars(select(FoodItem).where(FoodItem.id.in_(ids))).all() if ids else []
    return {f.id: f for f in rows}


def foods_by_codes(db: Session, codes: Iterable[str]) -> dict[str, FoodItem]:
    codes = set(codes)
    rows = db.scalars(select(FoodItem).where(FoodItem.code.in_(codes))).all() if codes else []
    return {f.code: f for f in rows}


def validate_label_set(db: Session, labels: list[str]) -> None:
    """A model's class labels must all exist in the catalogue (catalogue/model compatibility)."""
    known = foods_by_codes(db, labels)
    missing = [lbl for lbl in labels if lbl not in known]
    if missing:
        raise ValidationFailed("Some model class labels are not in the food catalogue.",
                               code="LABELS_NOT_IN_CATALOGUE", details={"missing_labels": missing})


# --- administration ----------------------------------------------------------------------

def _category_by_code(db: Session, code: str) -> FoodCategory:
    cat = db.scalar(select(FoodCategory).where(FoodCategory.code == code))
    if cat is None:
        raise ValidationFailed(f"Unknown food category '{code}'.", code="CATEGORY_NOT_FOUND")
    return cat


def create_category(db: Session, admin: User, **data) -> FoodCategory:
    if db.scalar(select(FoodCategory.id).where(FoodCategory.code == data["code"])):
        raise Conflict("A category with this code already exists.")
    cat = FoodCategory(**data)
    db.add(cat)
    db.flush()
    audit_service.record(db, admin, "catalogue.category_create", "food_category", cat.id, {"code": cat.code})
    return cat


def create_source(db: Session, admin: User, **data) -> NutritionalDataSource:
    if db.scalar(select(NutritionalDataSource.id).where(NutritionalDataSource.code == data["code"])):
        raise Conflict("A data source with this code already exists.")
    src = NutritionalDataSource(**data)
    db.add(src)
    db.flush()
    audit_service.record(db, admin, "catalogue.source_create", "nutritional_data_source", src.id, {"code": src.code})
    return src


def list_sources(db: Session) -> list[NutritionalDataSource]:
    return list(db.scalars(select(NutritionalDataSource).order_by(NutritionalDataSource.name)).all())


def create_food(db: Session, admin: User, *, category_code: str, **data) -> FoodItem:
    if db.scalar(select(FoodItem.id).where(FoodItem.code == data["code"])):
        raise Conflict("A food with this code already exists.")
    food = FoodItem(category_id=_category_by_code(db, category_code).id, **data)
    db.add(food)
    db.flush()
    audit_service.record(db, admin, "catalogue.food_create", "food_item", food.id, {"code": food.code})
    return food


def update_food(db: Session, admin: User, food_id: uuid.UUID, *, category_code: str | None = None, **data) -> FoodItem:
    food = get_food(db, food_id)
    if "code" in data and data["code"] != food.code:
        raise ValidationFailed("A food code cannot be changed because trained models use it as a class label.")
    if category_code:
        food.category_id = _category_by_code(db, category_code).id
    for k, v in data.items():
        setattr(food, k, v)
    audit_service.record(db, admin, "catalogue.food_update", "food_item", food.id,
                         {"fields": sorted([*data.keys(), *(["category"] if category_code else [])])})
    return food


def add_nutrition(db: Session, admin: User, food_id: uuid.UUID, *, source_id: uuid.UUID, **values) -> NutritionalInformation:
    """Add a new composition record; the previous one is kept (not current) for traceability."""
    food = get_food(db, food_id)
    if db.get(NutritionalDataSource, source_id) is None:
        raise ValidationFailed("Unknown nutritional data source.", code="SOURCE_NOT_FOUND")
    db.execute(update(NutritionalInformation).where(NutritionalInformation.food_id == food.id)
               .values(is_current=False))
    info = NutritionalInformation(food_id=food.id, source_id=source_id, is_current=True, **values)
    db.add(info)
    db.flush()
    db.refresh(food)
    audit_service.record(db, admin, "catalogue.nutrition_update", "food_item", food.id,
                         {"nutritional_information_id": str(info.id)})
    return info


def add_household_measure(db: Session, admin: User, food_id: uuid.UUID, **data) -> HouseholdMeasure:
    food = get_food(db, food_id)
    if db.get(NutritionalDataSource, data["source_id"]) is None:
        raise ValidationFailed("Unknown nutritional data source.", code="SOURCE_NOT_FOUND")
    m = HouseholdMeasure(food_id=food.id, **data)
    db.add(m)
    db.flush()
    audit_service.record(db, admin, "catalogue.household_measure_create", "food_item", food.id, {"name": m.name_en})
    return m
