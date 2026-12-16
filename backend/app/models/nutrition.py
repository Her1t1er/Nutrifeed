"""Results of the analysis: meal nutrient totals, the rule-based category and recommendations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, JSONType, UUIDPrimaryKey, utcnow
from app.models.food import NutrientColumns

if TYPE_CHECKING:
    from app.models.meal import MealRecord


class NutritionCategory(Base, UUIDPrimaryKey, CreatedAt):
    """Balanced / needs improvement / nutritionally limited / not applicable."""

    __tablename__ = "nutrition_categories"

    code: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_rw: Mapped[str] = mapped_column(String(120))
    description_en: Mapped[str] = mapped_column(Text)
    description_rw: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class MealNutrition(Base, UUIDPrimaryKey, CreatedAt, NutrientColumns):
    """Estimated nutrient totals for one meal (NULL = could not be calculated)."""

    __tablename__ = "meal_nutrition"

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), unique=True)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    food_contributions: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    limitations: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    meal: Mapped[MealRecord] = relationship(back_populates="nutrition")


class MealClassification(Base, UUIDPrimaryKey, CreatedAt):
    __tablename__ = "meal_classifications"

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), unique=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("nutrition_categories.id", ondelete="RESTRICT"))
    # Findings are stored as keys + parameters and rendered in the reader's language.
    strengths: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    gaps: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    limitations: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    facts: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    rules_version: Mapped[str] = mapped_column(String(40))

    meal: Mapped[MealRecord] = relationship(back_populates="classification")
    category: Mapped[NutritionCategory] = relationship()


class NutritionRecommendation(Base, UUIDPrimaryKey, CreatedAt):
    """A recommendation key; its text is rendered from app/content/templates.json at read time."""

    __tablename__ = "nutrition_recommendations"

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(60))
    priority: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    templates_version: Mapped[str] = mapped_column(String(40))

    meal: Mapped[MealRecord] = relationship(back_populates="recommendations")
