"""Food catalogue: categories, foods, composition data (with its source) and household measures."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPrimaryKey

# Nutrients tracked per food and per meal (column names are shared by both tables).
NUTRIENT_FIELDS = ("energy_kcal", "protein_g", "carbohydrate_g", "fat_g", "fibre_g", "iron_mg", "zinc_mg",
                   "calcium_mg", "vitamin_a_ug_rae", "vitamin_c_mg")


class NutrientColumns:
    """Nutrient values; NULL means "not available", never zero."""

    energy_kcal: Mapped[float | None] = mapped_column(Float)
    protein_g: Mapped[float | None] = mapped_column(Float)
    carbohydrate_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)
    fibre_g: Mapped[float | None] = mapped_column(Float)
    iron_mg: Mapped[float | None] = mapped_column(Float)
    zinc_mg: Mapped[float | None] = mapped_column(Float)
    calcium_mg: Mapped[float | None] = mapped_column(Float)
    vitamin_a_ug_rae: Mapped[float | None] = mapped_column(Float)
    vitamin_c_mg: Mapped[float | None] = mapped_column(Float)


class FoodCategory(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "food_categories"

    code: Mapped[str] = mapped_column(String(50), unique=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_rw: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    # Food group used for dietary-diversity rules (see app/content/nutrition_rules.json).
    diversity_group: Mapped[str] = mapped_column(String(50))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class NutritionalDataSource(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "nutritional_data_sources"

    code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    citation: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(500))
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified")
    notes: Mapped[str | None] = mapped_column(Text)


class FoodItem(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "food_items"

    # Stable code; trained models use it as their class label, so it never changes.
    code: Mapped[str] = mapped_column(String(60), unique=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_rw: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("food_categories.id", ondelete="RESTRICT"), index=True)
    image_reference: Mapped[str | None] = mapped_column(String(500))
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    standard_serving_g: Mapped[float | None] = mapped_column(Float)
    serving_source_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("nutritional_data_sources.id", ondelete="SET NULL"))
    density_g_per_ml: Mapped[float | None] = mapped_column(Float)

    category: Mapped[FoodCategory] = relationship()
    serving_source: Mapped[NutritionalDataSource | None] = relationship()
    household_measures: Mapped[list[HouseholdMeasure]] = relationship(
        back_populates="food", cascade="all, delete-orphan", passive_deletes=True,
        order_by="HouseholdMeasure.grams")
    nutrition_records: Mapped[list[NutritionalInformation]] = relationship(
        back_populates="food", cascade="all, delete-orphan", passive_deletes=True,
        order_by="NutritionalInformation.created_at")
    # The composition record currently used for calculations (older ones are kept for traceability).
    current_nutrition: Mapped[NutritionalInformation | None] = relationship(
        primaryjoin="and_(FoodItem.id == NutritionalInformation.food_id, NutritionalInformation.is_current.is_(True))",
        uselist=False, viewonly=True)


class NutritionalInformation(Base, UUIDPrimaryKey, Timestamps, NutrientColumns):
    """Nutrient values per ``reference_quantity`` ``reference_unit`` (normally per 100 g)."""

    __tablename__ = "nutritional_information"
    __table_args__ = (Index("ix_nutritional_information_food_current", "food_id", "is_current"),)

    food_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("food_items.id", ondelete="CASCADE"))
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("nutritional_data_sources.id", ondelete="RESTRICT"))
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    reference_quantity: Mapped[float] = mapped_column(Float, default=100.0)
    reference_unit: Mapped[str] = mapped_column(String(10), default="g")

    food: Mapped[FoodItem] = relationship(back_populates="nutrition_records")
    source: Mapped[NutritionalDataSource] = relationship()


class HouseholdMeasure(Base, UUIDPrimaryKey, Timestamps):
    """A local measure (cup, ladle, piece...) and its weight in grams for one food."""

    __tablename__ = "household_measures"

    food_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("food_items.id", ondelete="CASCADE"), index=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_rw: Mapped[str | None] = mapped_column(String(80))
    grams: Mapped[float] = mapped_column(Float)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("nutritional_data_sources.id", ondelete="RESTRICT"))

    food: Mapped[FoodItem] = relationship(back_populates="household_measures")
    source: Mapped[NutritionalDataSource] = relationship()
