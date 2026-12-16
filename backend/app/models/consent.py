"""Per-photo training consent, its withdrawals, and the training copies made from consented photos."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, JSONType, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import ConsentStatus, TrainingExampleStatus

if TYPE_CHECKING:
    from app.models.meal import MealRecord


class ImageConsent(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "image_consents"

    meal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("meal_records.id", ondelete="SET NULL"),
                                                      unique=True)
    image_sha256: Mapped[str | None] = mapped_column(String(64))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    child_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("children.id", ondelete="SET NULL"))
    status: Mapped[ConsentStatus] = mapped_column(str_enum(ConsentStatus, "consent_status"), index=True)
    guardian_attested: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_text_version: Mapped[str] = mapped_column(String(40))
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("model_versions.id", ondelete="SET NULL"))
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    meal: Mapped[MealRecord | None] = relationship(back_populates="consent")
    training_examples: Mapped[list[TrainingExample]] = relationship(
        back_populates="consent", order_by="TrainingExample.created_at")
    withdrawals: Mapped[list[ConsentWithdrawal]] = relationship(
        back_populates="consent", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ConsentWithdrawal.created_at")

    @property
    def active_example(self) -> TrainingExample | None:
        """The training copy that is still in use (not withdrawn), if any."""
        for example in reversed(self.training_examples):
            if example.status != TrainingExampleStatus.WITHDRAWN:
                return example
        return None


class ConsentWithdrawal(Base, UUIDPrimaryKey, CreatedAt):
    """What a withdrawal affected, so a retraining decision can be made for models that used the photo."""

    __tablename__ = "consent_withdrawals"

    consent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("image_consents.id", ondelete="CASCADE"), index=True)
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    training_copy_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    affected_dataset_versions: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    affected_model_versions: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    retraining_review_required: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    consent: Mapped[ImageConsent] = relationship(back_populates="withdrawals")


class TrainingExample(Base, UUIDPrimaryKey, Timestamps):
    """A consented copy of a meal photo with its confirmed labels (stored apart from meal photos)."""

    __tablename__ = "training_examples"

    consent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("image_consents.id", ondelete="RESTRICT"), index=True)
    storage_key: Mapped[str | None] = mapped_column(String(300))  # NULL once the copy is deleted
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    perceptual_hash: Mapped[str] = mapped_column(String(16))
    labels: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    source_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL"))
    status: Mapped[TrainingExampleStatus] = mapped_column(
        str_enum(TrainingExampleStatus, "training_example_status"), default=TrainingExampleStatus.PENDING_REVIEW,
        index=True)
    review_reasons: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    quality_metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    consent: Mapped[ImageConsent] = relationship(back_populates="training_examples")
