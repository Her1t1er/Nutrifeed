from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import MealStatus, MealType, RecognitionStatus
from app.schemas.nutrition import ClassificationOut, NutritionOut, RecommendationsOut
from app.schemas.recognition import ConfirmedFoodOut, PredictionOut


class MealSummaryFoodOut(BaseModel):
    food_code: str
    name_en: str
    name_rw: str | None
    quantity_grams: float | None


class MealSummaryOut(BaseModel):
    id: uuid.UUID
    child_id: uuid.UUID
    child_name: str
    meal_type: MealType
    meal_date: datetime
    status: MealStatus
    recognition_status: RecognitionStatus
    child_age_months: int
    confirmed_foods: list[str]
    foods: list[MealSummaryFoodOut]
    category: str | None
    energy_kcal: float | None
    totals: dict[str, float | None] | None
    nutrition_complete: bool | None
    has_image: bool
    image_url: str | None
    consent_status: str
    created_at: datetime


class MealDetailOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    child_id: uuid.UUID
    child_name: str
    meal_type: MealType
    meal_date: datetime
    child_age_months: int
    status: MealStatus
    recognition_status: RecognitionStatus
    model_version: str | None
    is_mock: bool
    image_url: str | None
    predictions: list[PredictionOut]
    confirmed: bool
    confirmed_foods: list[ConfirmedFoodOut]
    unsupported_foods: list[dict[str, Any]]
    nutrition: NutritionOut | None
    classification: ClassificationOut | None
    recommendations: RecommendationsOut | None
    consent: dict[str, Any]
    created_at: datetime
    updated_at: datetime
