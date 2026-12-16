"""Enumerations stored as constrained strings (see ``app.database.base.str_enum``)."""

from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    PARENT = "parent"
    TEACHER = "teacher"
    CHW = "chw"
    ADMIN = "admin"


class Language(str, enum.Enum):
    EN = "en"
    RW = "rw"


class Gender(str, enum.Enum):
    FEMALE = "female"
    MALE = "male"


class AccessLevel(str, enum.Enum):
    VIEW = "view"
    MANAGE = "manage"


class MealType(str, enum.Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class MealStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    AWAITING_PORTIONS = "awaiting_portions"
    COMPLETED = "completed"
    FAILED = "failed"


class RecognitionStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"
    NOT_RUN = "not_run"


class PredictionType(str, enum.Enum):
    TOP_K = "top_k"
    MULTI_LABEL = "multi_label"
    DETECTION = "detection"


class ConfirmationSource(str, enum.Enum):
    AI_SUGGESTION = "ai_suggestion"
    CATALOGUE = "catalogue"


class PortionUnit(str, enum.Enum):
    GRAM = "g"
    MILLILITRE = "ml"
    SERVING = "serving"
    HOUSEHOLD = "household"


class NutritionCategoryCode(str, enum.Enum):
    BALANCED = "balanced"
    NEEDS_IMPROVEMENT = "needs_improvement"
    LIMITED = "limited"
    NOT_APPLICABLE = "not_applicable"


class ConsentStatus(str, enum.Enum):
    GRANTED = "granted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"


class TrainingExampleStatus(str, enum.Enum):
    PENDING_REVIEW = "pending_review"
    ELIGIBLE = "eligible"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class DatasetVersionStatus(str, enum.Enum):
    PREPARING = "preparing"
    READY = "ready"
    FAILED = "failed"


class DatasetSplit(str, enum.Enum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class ModelTaskType(str, enum.Enum):
    SINGLE_LABEL = "single_label"
    MULTI_LABEL = "multi_label"
    DETECTION = "detection"


class ModelStatus(str, enum.Enum):
    REGISTERED = "registered"
    APPROVED = "approved"
    REJECTED = "rejected"
    ACTIVE = "active"
    RETIRED = "retired"


class TrainingJobStatus(str, enum.Enum):
    PENDING = "pending"
    AWAITING_EXTERNAL_TRAINING = "awaiting_external_training"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
