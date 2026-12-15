"""Recognizer interface and implementations.

The rest of the backend depends only on :class:`Recognizer` and :class:`RecognitionOutput`, so the
MobileNetV2 classifier can later be replaced or extended by a multi-label or detection model without
changes to the API, confirmation or nutrition modules.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

from app.ai.model_config import ModelConfig
from app.ai.preprocessing import preprocess_bytes
from app.models.enums import ModelTaskType, PredictionType


@dataclass(frozen=True)
class LabelScore:
    label: str
    score: float
    rank: int
    above_threshold: bool | None = None
    box: tuple[float, float, float, float] | None = None  # reserved for detection models


@dataclass(frozen=True)
class RecognitionOutput:
    prediction_type: PredictionType
    scores: list[LabelScore]
    model_version: str
    is_mock: bool
    notes: list[str] = field(default_factory=list)


class Recognizer(ABC):
    """Anything that turns image bytes into ranked food-label scores."""

    version: str
    task_type: ModelTaskType
    class_labels: list[str]
    is_mock: bool = False
    multi_label_threshold: float | None = None

    @abstractmethod
    def predict_probabilities(self, image_bytes: bytes) -> np.ndarray:
        """Return a 1-D array of len(class_labels) probabilities (softmax or sigmoid)."""

    def recognize(self, image_bytes: bytes, top_k: int) -> RecognitionOutput:
        probs = np.asarray(self.predict_probabilities(image_bytes), dtype=np.float64).reshape(-1)
        if probs.shape[0] != len(self.class_labels):
            raise ValueError(f"model returned {probs.shape[0]} scores for {len(self.class_labels)} labels")
        return rank_predictions(probs, self.class_labels, top_k, self.task_type, self.multi_label_threshold,
                                self.version, self.is_mock)


def rank_predictions(probs: np.ndarray, labels: list[str], top_k: int, task_type: ModelTaskType,
                     threshold: float | None, version: str, is_mock: bool) -> RecognitionOutput:
    if not np.all(np.isfinite(probs)):
        raise ValueError("model returned non-finite scores")
    order = np.argsort(-probs, kind="stable")
    notes: list[str] = []
    if task_type == ModelTaskType.MULTI_LABEL:
        assert threshold is not None
        above = [i for i in order if probs[i] >= threshold]
        # Top-k suggestions, plus every further label the model considers present.
        chosen = list(order[:top_k]) + [i for i in above if i not in order[:top_k]]
        scores = [LabelScore(labels[i], round(float(probs[i]), 4), r + 1, bool(probs[i] >= threshold))
                  for r, i in enumerate(chosen)]
        ptype = PredictionType.MULTI_LABEL
    else:
        scores = [LabelScore(labels[i], round(float(probs[i]), 4), r + 1) for r, i in enumerate(order[:top_k])]
        ptype = PredictionType.TOP_K
        notes.append("single_label_model")
    return RecognitionOutput(ptype, scores, version, is_mock, notes)


class KerasRecognizer(Recognizer):
    def __init__(self, model, config: ModelConfig):
        self.model = model
        self.version = config.version
        self.task_type = config.task_type
        self.class_labels = list(config.class_labels)
        self.input_size = config.input_size
        self.multi_label_threshold = config.multi_label_threshold

    def predict_probabilities(self, image_bytes: bytes) -> np.ndarray:
        batch = preprocess_bytes(image_bytes, self.input_size)
        out = self.model(batch, training=False)
        return np.asarray(out)[0]


class MockRecognizer(Recognizer):
    """DEVELOPMENT/TEST ONLY. Produces deterministic pseudo-scores from the image hash.
    Its output is always flagged ``is_mock=True`` and must never be presented as a real AI prediction."""

    is_mock = True

    def __init__(self, class_labels: list[str], version: str = "mock-development"):
        self.version = version
        self.task_type = ModelTaskType.SINGLE_LABEL
        self.class_labels = list(class_labels)

    def predict_probabilities(self, image_bytes: bytes) -> np.ndarray:
        seed = int.from_bytes(hashlib.sha256(image_bytes).digest()[:8], "big")
        logits = np.random.default_rng(seed).normal(0, 2, len(self.class_labels))
        e = np.exp(logits - logits.max())
        return e / e.sum()
