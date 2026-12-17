"""Continuous learning: dataset versions, training jobs, model versions and their evaluations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Double, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, JSONType, Timestamps, UUIDPrimaryKey, str_enum
from app.models.consent import TrainingExample
from app.models.enums import DatasetSplit, DatasetVersionStatus, ModelStatus, ModelTaskType, TrainingJobStatus


class DatasetVersion(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "dataset_versions"

    version: Mapped[str] = mapped_column(String(60), unique=True)
    status: Mapped[DatasetVersionStatus] = mapped_column(str_enum(DatasetVersionStatus, "dataset_version_status"),
                                                         default=DatasetVersionStatus.PREPARING)
    label_set: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    counts: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    manifest_key: Mapped[str | None] = mapped_column(String(300))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    examples: Mapped[list[DatasetVersionExample]] = relationship(
        back_populates="dataset_version", cascade="all, delete-orphan", passive_deletes=True)


class DatasetVersionExample(Base, UUIDPrimaryKey, CreatedAt):
    """Membership of a training example in a dataset version (frozen split)."""

    __tablename__ = "dataset_version_examples"
    __table_args__ = (UniqueConstraint("dataset_version_id", "training_example_id", name="version_example"),)

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dataset_versions.id", ondelete="CASCADE"),
                                                          index=True)
    training_example_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("training_examples.id", ondelete="CASCADE"),
                                                           index=True)
    split: Mapped[DatasetSplit] = mapped_column(str_enum(DatasetSplit, "dataset_split"))
    duplicate_group: Mapped[str] = mapped_column(String(40))
    # Set when consent is withdrawn: the example is excluded from all future training with this version.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    dataset_version: Mapped[DatasetVersion] = relationship(back_populates="examples")
    training_example: Mapped[TrainingExample] = relationship()


class ModelVersion(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "model_versions"
    __table_args__ = (
        # At most one active model at a time.
        Index("uq_model_versions_single_active", "is_active", unique=True,
              postgresql_where=text("is_active"), sqlite_where=text("is_active = 1")),
    )

    version: Mapped[str] = mapped_column(String(80), unique=True)
    architecture: Mapped[str] = mapped_column(String(60), default="mobilenet_v2")
    # "server": the API runs the model (Keras). "browser": the app runs it on the device (TensorFlow.js)
    # and sends the scores with the photo; the API only checks and ranks them.
    runtime: Mapped[str] = mapped_column(String(20), default="server", server_default="server")
    task_type: Mapped[ModelTaskType] = mapped_column(str_enum(ModelTaskType, "model_task_type"),
                                                     default=ModelTaskType.SINGLE_LABEL)
    artifact_path: Mapped[str] = mapped_column(String(300))  # relative to MODEL_DIR
    artifact_sha256: Mapped[str | None] = mapped_column(String(64))
    class_labels: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    input_size: Mapped[int] = mapped_column(Integer, default=224)
    preprocessing: Mapped[str] = mapped_column(String(40), default="mobilenet_v2")
    multi_label_threshold: Mapped[float | None] = mapped_column(Double)
    status: Mapped[ModelStatus] = mapped_column(str_enum(ModelStatus, "model_status"), default=ModelStatus.REGISTERED,
                                                index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL"))
    # model_versions <-> training_jobs reference each other; the migration adds these FKs afterwards.
    training_job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("training_jobs.id", ondelete="SET NULL", use_alter=True))
    deployed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deployed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)

    dataset_version: Mapped[DatasetVersion | None] = relationship()
    evaluations: Mapped[list[ModelEvaluation]] = relationship(
        back_populates="model_version", foreign_keys="ModelEvaluation.model_version_id",
        cascade="all, delete-orphan", passive_deletes=True, order_by="ModelEvaluation.created_at")


class ModelEvaluation(Base, UUIDPrimaryKey, CreatedAt):
    """Held-out test metrics for a model version and whether they met the deployment criteria."""

    __tablename__ = "model_evaluations"

    model_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("model_versions.id", ondelete="CASCADE"),
                                                        index=True)
    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dataset_versions.id", ondelete="SET NULL"))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    criteria: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    compared_to_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL"))
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    failure_reasons: Mapped[list[Any]] = mapped_column(JSONType, default=list)
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)

    model_version: Mapped[ModelVersion] = relationship(back_populates="evaluations",
                                                       foreign_keys=[model_version_id])


class TrainingJob(Base, UUIDPrimaryKey, Timestamps):
    """Training runs outside the API (e.g. Google Colab); this row tracks the request and its result."""

    __tablename__ = "training_jobs"

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dataset_versions.id", ondelete="RESTRICT"))
    base_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL"))
    status: Mapped[TrainingJobStatus] = mapped_column(str_enum(TrainingJobStatus, "training_job_status"),
                                                      default=TrainingJobStatus.PENDING)
    environment: Mapped[str] = mapped_column(String(60))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    job_spec_key: Mapped[str | None] = mapped_column(String(300))
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    result_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL", use_alter=True))
    notes: Mapped[str | None] = mapped_column(Text)

    dataset_version: Mapped[DatasetVersion] = relationship()
