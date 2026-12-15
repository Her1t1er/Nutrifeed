from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class FoodCategoryOut(ORMModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_rw: str | None
    description: str | None
    diversity_group: str
    sort_order: int


class DataSourceOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    citation: str | None
    url: str | None
    verification_status: str


class HouseholdMeasureOut(ORMModel):
    id: uuid.UUID
    name_en: str
    name_rw: str | None
    grams: float


class NutrientValues(BaseModel):
    """Values in the stated unit. null = not available (it does NOT mean zero)."""

    energy_kcal: float | None = None
    protein_g: float | None = None
    carbohydrate_g: float | None = None
    fat_g: float | None = None
    fibre_g: float | None = None
    iron_mg: float | None = None
    zinc_mg: float | None = None
    calcium_mg: float | None = None
    vitamin_a_ug_rae: float | None = None
    vitamin_c_mg: float | None = None


class FoodNutritionOut(NutrientValues):
    id: uuid.UUID
    reference_quantity: float
    reference_unit: str
    source: DataSourceOut


class FoodOut(BaseModel):
    id: uuid.UUID
    code: str = Field(description="Stable label, also used as the AI model class label")
    name_en: str
    name_rw: str | None
    description: str | None
    category: FoodCategoryOut
    image_reference: str | None
    is_available: bool
    standard_serving_g: float | None
    portion_units: list[str] = Field(description="Units accepted for portions of this food")
    household_measures: list[HouseholdMeasureOut]
    has_nutrition_data: bool


class FoodDetailOut(FoodOut):
    nutrition: FoodNutritionOut | None


# --- admin -------------------------------------------------------------------------------

class FoodCategoryIn(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,49}$")
    name_en: str = Field(min_length=1, max_length=120)
    name_rw: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    diversity_group: Literal["staple", "protein", "vegetables_fruit", "other"]
    sort_order: int = 0


class DataSourceIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9][a-z0-9_\-.]{1,79}$")
    name: str = Field(min_length=1, max_length=255)
    citation: str | None = Field(default=None, max_length=4000)
    url: str | None = Field(default=None, max_length=500)
    verification_status: Literal["verified", "unverified"] = "unverified"
    notes: str | None = Field(default=None, max_length=4000)


class FoodIn(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,59}$")
    name_en: str = Field(min_length=1, max_length=120)
    name_rw: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    category_code: str
    image_reference: str | None = Field(default=None, max_length=500)
    is_available: bool = True
    standard_serving_g: float | None = Field(default=None, gt=0, le=2000)
    density_g_per_ml: float | None = Field(default=None, gt=0, le=3)


class FoodUpdate(BaseModel):
    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_rw: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    category_code: str | None = None
    image_reference: str | None = Field(default=None, max_length=500)
    is_available: bool | None = None
    standard_serving_g: float | None = Field(default=None, gt=0, le=2000)
    density_g_per_ml: float | None = Field(default=None, gt=0, le=3)


class NutritionIn(BaseModel):
    source_id: uuid.UUID
    reference_quantity: float = Field(default=100.0, gt=0)
    reference_unit: Literal["g"] = "g"
    energy_kcal: float | None = Field(default=None, ge=0, le=1000)
    protein_g: float | None = Field(default=None, ge=0, le=100)
    carbohydrate_g: float | None = Field(default=None, ge=0, le=100)
    fat_g: float | None = Field(default=None, ge=0, le=100)
    fibre_g: float | None = Field(default=None, ge=0, le=100)
    iron_mg: float | None = Field(default=None, ge=0, le=200)
    zinc_mg: float | None = Field(default=None, ge=0, le=200)
    calcium_mg: float | None = Field(default=None, ge=0, le=5000)
    vitamin_a_ug_rae: float | None = Field(default=None, ge=0, le=50000)
    vitamin_c_mg: float | None = Field(default=None, ge=0, le=5000)


class HouseholdMeasureIn(BaseModel):
    name_en: str = Field(min_length=1, max_length=80)
    name_rw: str | None = Field(default=None, max_length=80)
    grams: float = Field(gt=0, le=2000)
    source_id: uuid.UUID
