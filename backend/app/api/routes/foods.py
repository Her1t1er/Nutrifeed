from __future__ import annotations

import uuid

from fastapi import APIRouter, Query

from app.api.presenters import food_out
from app.core.dependencies import DB, CurrentUser
from app.schemas.common import ERROR_RESPONSES
from app.schemas.food import FoodCategoryOut, FoodDetailOut, FoodOut
from app.services import food_service

router = APIRouter(prefix="/foods", tags=["Food catalogue"], responses=ERROR_RESPONSES)


@router.get("", response_model=list[FoodOut])
def list_foods(_: CurrentUser, db: DB, category: str | None = Query(None, max_length=50),
               q: str | None = Query(None, max_length=60, description="Search English/Kinyarwanda names")):
    """The complete list of supported foods. Users can confirm any of them, not only the AI suggestions."""
    return [food_out(f) for f in food_service.list_foods(db, category=category, q=q)]


@router.get("/categories", response_model=list[FoodCategoryOut])
def list_categories(_: CurrentUser, db: DB):
    return food_service.list_categories(db)


@router.get("/{food_id}", response_model=FoodDetailOut)
def get_food(food_id: uuid.UUID, _: CurrentUser, db: DB):
    """Food details including composition per 100 g and its data source."""
    return food_out(food_service.get_food(db, food_id), detail=True)
