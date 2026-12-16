"""AI suggestions, the foods the user confirmed, and the portion of each confirmed food."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import ConfirmationSource, PortionUnit, PredictionType
from app.models.food import FoodItem, HouseholdMeasure

if TYPE_CHECKING:
    from app.models.meal import MealRecord


class RecognitionPrediction(Base, UUIDPrimaryKey, CreatedAt):
    __tablename__ = "recognition_predictions"

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("food_items.id", ondelete="SET NULL"))
    class_label: Mapped[str] = mapped_column(String(60))
    confidence: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)
    prediction_type: Mapped[PredictionType] = mapped_column(str_enum(PredictionType, "prediction_type"),
                                                            default=PredictionType.TOP_K)
    above_threshold: Mapped[bool | None] = mapped_column(Boolean)
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("model_versions.id", ondelete="SET NULL"))
    # Kept as text so the label survives even if the model version row is removed.
    model_version_label: Mapped[str] = mapped_column(String(80))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)

    meal: Mapped[MealRecord] = relationship(back_populates="predictions")
    food: Mapped[FoodItem | None] = relationship()


class ConfirmedFood(Base, UUIDPrimaryKey, CreatedAt):
    __tablename__ = "confirmed_foods"
    __table_args__ = (UniqueConstraint("meal_id", "food_id", name="meal_food"),)

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("food_items.id", ondelete="RESTRICT"), index=True)
    source: Mapped[ConfirmationSource] = mapped_column(str_enum(ConfirmationSource, "confirmation_source"))
    matched_prediction_rank: Mapped[int | None] = mapped_column(Integer)
    confirmed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    meal: Mapped[MealRecord] = relationship(back_populates="confirmed_foods")
    food: Mapped[FoodItem] = relationship()
    portion: Mapped[FoodPortion | None] = relationship(
        back_populates="confirmed_food", uselist=False, cascade="all, delete-orphan", passive_deletes=True)


class FoodPortion(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "food_portions"

    confirmed_food_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("confirmed_foods.id", ondelete="CASCADE"),
                                                         unique=True)
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[PortionUnit] = mapped_column(str_enum(PortionUnit, "portion_unit"))
    household_measure_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("household_measures.id", ondelete="SET NULL"))
    # The quantity converted to grams: the value the nutrition engine uses.
    quantity_grams: Mapped[float] = mapped_column(Float)
    entered_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    confirmed_food: Mapped[ConfirmedFood] = relationship(back_populates="portion")
    household_measure: Mapped[HouseholdMeasure | None] = relationship()
