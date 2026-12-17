from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ConfirmationSource, MealStatus, PortionUnit, RecognitionStatus


class PredictionOut(BaseModel):
    food_id: uuid.UUID | None
    food_code: str
    food_name: str = Field(description="Kinyarwanda name where available (the name families use)")
    food_name_en: str | None
    food_name_rw: str | None
    confidence: float = Field(description="Model output probability (0-1). Not a guarantee of correctness.")
    rank: int
    above_threshold: bool | None = Field(default=None, description="Multi-label models only")


class RecognitionOut(BaseModel):
    meal_id: uuid.UUID
    status: MealStatus
    recognition_status: RecognitionStatus
    requires_confirmation: bool = True
    model_version: str | None
    is_mock: bool = Field(description="True when suggestions come from the development mock, not a trained model")
    model_task_type: str | None
    predictions: list[PredictionOut]
    notices: list[str]
    image_url: str | None


class ClientPredictionsIn(BaseModel):
    """Scores from a model that ran in the app (sent as JSON in the ``client_predictions`` form field)."""
    model_config = ConfigDict(extra="forbid")

    model_version: str = Field(min_length=1, max_length=80)
    scores: list[float] = Field(min_length=1, max_length=500, description="One score per class label, in order")


class ActiveModelInfoOut(BaseModel):
    """What the app needs to run the active food recognition model on the device."""
    available: bool
    runtime: str | None = Field(description="'browser': the app runs the model; 'server': the API runs it")
    model_version: str | None
    is_mock: bool
    task_type: str | None
    class_labels: list[str]
    input_size: int | None
    preprocessing: str | None
    multi_label_threshold: float | None
    model_url: str | None = Field(description="Path of model.json for browser models, relative to the app")


class ConfirmedFoodIn(BaseModel):
    food_id: uuid.UUID


class UnsupportedFoodIn(BaseModel):
    name: str = Field(min_length=1, max_length=80, description="Food that is not in the catalogue")
    note: str | None = Field(default=None, max_length=200)


class ConfirmRequest(BaseModel):
    meal_id: uuid.UUID | None = Field(default=None, description="Optional; must match the path if given")
    confirmed_foods: list[ConfirmedFoodIn] = Field(min_length=1, max_length=20)
    unsupported_foods: list[UnsupportedFoodIn] = Field(default_factory=list, max_length=10)


class PortionOut(BaseModel):
    id: uuid.UUID
    quantity: float
    unit: PortionUnit
    household_measure_id: uuid.UUID | None
    quantity_grams: float


class ConfirmedFoodOut(BaseModel):
    id: uuid.UUID
    food_id: uuid.UUID
    food_code: str
    name_en: str
    name_rw: str | None
    source: ConfirmationSource
    matched_prediction_rank: int | None
    portion: PortionOut | None


class ConfirmedFoodsOut(BaseModel):
    meal_id: uuid.UUID
    status: MealStatus
    confirmed: bool
    confirmed_foods: list[ConfirmedFoodOut]
    unsupported_foods: list[dict[str, Any]]


class PortionIn(BaseModel):
    food_id: uuid.UUID = Field(description="A confirmed food of this meal")
    quantity: float = Field(gt=0, le=5000)
    unit: PortionUnit
    household_measure_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _measure(self):
        if self.unit == PortionUnit.HOUSEHOLD and self.household_measure_id is None:
            raise ValueError("household_measure_id is required when unit is 'household'")
        return self


class PortionsRequest(BaseModel):
    portions: list[PortionIn] = Field(min_length=1, max_length=20)


class PortionUpdate(BaseModel):
    quantity: float = Field(gt=0, le=5000)
    unit: PortionUnit
    household_measure_id: uuid.UUID | None = None
