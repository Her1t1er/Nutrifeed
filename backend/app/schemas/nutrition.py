from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import MealStatus
from app.schemas.food import NutrientValues


class FoodContributionOut(BaseModel):
    food_id: uuid.UUID
    food_code: str
    name_en: str
    name_rw: str | None
    quantity: float | None
    unit: str | None
    quantity_grams: float | None
    status: str = Field(description="calculated | missing_portion | missing_composition")
    nutrients: NutrientValues | None
    data_source: str | None
    data_verified: bool | None


class NutritionOut(BaseModel):
    meal_id: uuid.UUID
    status: MealStatus
    is_estimate: bool = True
    is_complete: bool = Field(description="False if any portion, composition value or food is missing")
    units: dict[str, str]
    totals: NutrientValues
    per_food: list[FoodContributionOut]
    limitations: list[str]
    calculated_at: datetime


class ClassificationOut(BaseModel):
    meal_id: uuid.UUID
    language: str
    category: str
    category_name: str
    explanation: str
    strengths: list[str]
    gaps: list[str]
    limitations: list[str]
    details: dict
    rules_version: str


class RecommendationOut(BaseModel):
    key: str
    priority: str
    title: str
    body: str


class RecommendationsOut(BaseModel):
    meal_id: uuid.UUID
    language: str
    recommendations: list[RecommendationOut]
    disclaimer: str
