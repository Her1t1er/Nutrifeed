from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import (
    DatasetVersionStatus, ModelStatus, ModelTaskType, TrainingExampleStatus, TrainingJobStatus,
)
from app.schemas.common import ORMModel


class TrainingExampleOut(ORMModel):
    id: uuid.UUID
    consent_id: uuid.UUID
    status: TrainingExampleStatus
    labels: list[str]
    review_reasons: list[str]
    quality_metrics: dict[str, Any]
    source_model_version_id: uuid.UUID | None
    has_image: bool
    created_at: datetime
    reviewed_at: datetime | None


class DatasetPrepareRequest(BaseModel):
    version: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,59}$")
    label_set: list[str] | None = Field(default=None, description="Food codes; default: all eligible labels")
    notes: str | None = Field(default=None, max_length=2000)


class DatasetVersionOut(ORMModel):
    id: uuid.UUID
    version: str
    status: DatasetVersionStatus
    label_set: list[str]
    counts: dict[str, Any]
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    notes: str | None


class TrainingJobIn(BaseModel):
    dataset_version_id: uuid.UUID
    base_model_version_id: uuid.UUID | None = None
    environment: str = Field(default="google_colab", max_length=60)
    parameters: dict[str, Any] = Field(default_factory=lambda: {
        "epochs_head": 10, "epochs_finetune": 10, "finetune_from_layer": 100, "batch_size": 32,
        "learning_rate_head": 1e-3, "learning_rate_finetune": 1e-5})
    notes: str | None = Field(default=None, max_length=2000)


class TrainingJobUpdate(BaseModel):
    status: TrainingJobStatus
    notes: str | None = Field(default=None, max_length=2000)


class TrainingJobOut(ORMModel):
    id: uuid.UUID
    dataset_version_id: uuid.UUID
    base_model_version_id: uuid.UUID | None
    status: TrainingJobStatus
    environment: str
    parameters: dict[str, Any]
    job_spec_key: str | None
    result_model_version_id: uuid.UUID | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ModelRegisterIn(BaseModel):
    artifact_path: str = Field(min_length=1, max_length=300,
                               description="Directory inside MODEL_DIR containing model.keras and model_config.json")
    dataset_version_id: uuid.UUID | None = None
    training_job_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class EvaluationIn(BaseModel):
    top1_accuracy: float = Field(ge=0, le=1)
    top3_accuracy: float | None = Field(default=None, ge=0, le=1,
                                        description="Required only when the top-3 deployment threshold is above 0")
    macro_f1: float | None = Field(default=None, ge=0, le=1)
    per_class: dict[str, dict[str, float]] = Field(default_factory=dict)
    test_examples: int | None = Field(default=None, ge=0)
    dataset_version_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class EvaluationOut(ORMModel):
    id: uuid.UUID
    model_version_id: uuid.UUID
    dataset_version_id: uuid.UUID | None
    metrics: dict[str, Any]
    criteria: dict[str, Any]
    compared_to_model_version_id: uuid.UUID | None
    passed: bool
    failure_reasons: list[str]
    created_at: datetime
    notes: str | None


class ModelVersionOut(ORMModel):
    id: uuid.UUID
    version: str
    architecture: str
    runtime: str
    task_type: ModelTaskType
    class_labels: list[str]
    input_size: int
    preprocessing: str
    multi_label_threshold: float | None
    status: ModelStatus
    is_active: bool
    dataset_version_id: uuid.UUID | None
    training_job_id: uuid.UUID | None
    deployed_at: datetime | None
    created_at: datetime
    notes: str | None


class ActiveModelOut(BaseModel):
    available: bool
    is_mock: bool
    model_version: str | None
    model: ModelVersionOut | None
    message: str | None


class AuditLogOut(ORMModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: str | None
    details: dict[str, Any]
    created_at: datetime
