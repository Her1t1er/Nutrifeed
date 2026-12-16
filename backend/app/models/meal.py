"""Meal records and their photos. Photo bytes live in object storage; only the reference is stored here."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, JSONType, Timestamps, UUIDPrimaryKey, str_enum
from app.models.child import Child
from app.models.enums import MealStatus, MealType, RecognitionStatus

if TYPE_CHECKING:
    from app.models.consent import ImageConsent
    from app.models.nutrition import MealClassification, MealNutrition, NutritionRecommendation
    from app.models.recognition import ConfirmedFood, RecognitionPrediction


class MealRecord(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "meal_records"
    __table_args__ = (Index("ix_meal_records_child_date", "child_id", "meal_date"),)

    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    child_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"))
    meal_type: Mapped[MealType] = mapped_column(str_enum(MealType, "meal_type"))
    meal_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Age at the time of the meal (rules depend on it; kept even if the date of birth is corrected later).
    child_age_months: Mapped[int] = mapped_column(Integer)
    status: Mapped[MealStatus] = mapped_column(str_enum(MealStatus, "meal_status"), default=MealStatus.UPLOADED,
                                               index=True)
    recognition_status: Mapped[RecognitionStatus] = mapped_column(
        str_enum(RecognitionStatus, "recognition_status"), default=RecognitionStatus.PENDING)
    recognition_message: Mapped[str | None] = mapped_column(String(300))
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("model_versions.id", ondelete="SET NULL"))
    recognition_is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    # Foods on the plate that are not in the catalogue: [{"name": ..., "note": ...}]
    unsupported_foods: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    analysis_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    child: Mapped[Child] = relationship()
    image: Mapped[MealImage | None] = relationship(
        back_populates="meal", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    # AI suggestions: kept apart from the confirmed foods and never used for calculations.
    predictions: Mapped[list[RecognitionPrediction]] = relationship(
        back_populates="meal", cascade="all, delete-orphan", passive_deletes=True,
        order_by="RecognitionPrediction.rank")
    confirmed_foods: Mapped[list[ConfirmedFood]] = relationship(
        back_populates="meal", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ConfirmedFood.created_at")
    nutrition: Mapped[MealNutrition | None] = relationship(
        back_populates="meal", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    classification: Mapped[MealClassification | None] = relationship(
        back_populates="meal", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    recommendations: Mapped[list[NutritionRecommendation]] = relationship(
        back_populates="meal", cascade="all, delete-orphan", passive_deletes=True,
        order_by="NutritionRecommendation.sort_order")
    # Consent records outlive the meal (meal_id is set to NULL) so withdrawals stay auditable.
    consent: Mapped[ImageConsent | None] = relationship(back_populates="meal", uselist=False)


class MealImage(Base, UUIDPrimaryKey, CreatedAt):
    __tablename__ = "meal_images"

    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_records.id", ondelete="CASCADE"), unique=True)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    storage_key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(50))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    perceptual_hash: Mapped[str] = mapped_column(String(16))

    meal: Mapped[MealRecord] = relationship(back_populates="image")
