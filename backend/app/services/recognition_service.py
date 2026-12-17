"""AI food recognition: runs the active model and stores its suggestions.

Predictions are suggestions only. They are stored apart from the user's confirmed foods and are never
used for nutrition calculations.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.ai.model_registry import registry
from app.ai.prediction import ClientScoresError, LabelScore, RecognitionOutput
from app.core.config import get_settings
from app.models.enums import MealStatus, ModelTaskType, PredictionType, RecognitionStatus
from app.models.meal import MealRecord
from app.models.recognition import RecognitionPrediction
from app.services import food_service

logger = logging.getLogger("nutrifeed.recognition")

NOTICE_CONFIRM = ("Confidence shows how sure the model is. It is not a guarantee that a suggestion is correct: "
                  "please confirm the foods, or choose them from the full list.")
NOTICE_SINGLE_LABEL = ("The current model suggests the single most likely food. If the plate has several foods, "
                       "select each of them from the full food list.")
NOTICE_MOCK = ("DEVELOPMENT MOCK: no trained model is deployed. These suggestions are generated for testing only "
               "and are NOT real AI predictions.")
NOTICE_UNAVAILABLE = "Food recognition is not available right now. Please select the foods from the full list."
NOTICE_FAILED = "The photo could not be analysed. Please select the foods from the full list."
# Reasons stored in meal.recognition_message when a browser model gave no usable scores.
NOTICE_DEVICE_DID_NOT_RUN = "Food recognition did not run on this device."
NOTICE_DEVICE_OLD_MODEL = "The app used an older food recognition model. Reload the app to get the new one."
NOTICE_DEVICE_SCORES_INVALID = "The food recognition result from this device could not be used."


@dataclass(frozen=True)
class ClientScores:
    """Scores computed on the user's device by a browser model (see BrowserRecognizer)."""
    model_version: str
    scores: list[float]


def run_recognition(db: Session, meal: MealRecord, image_bytes: bytes,
                    client_scores: ClientScores | None = None) -> None:
    meal.status = MealStatus.PROCESSING
    db.execute(delete(RecognitionPrediction).where(RecognitionPrediction.meal_id == meal.id))
    db.flush()
    db.expire(meal, ["predictions"])

    recognizer, active, reason = registry.resolve(db)
    meal.model_version_id = active.id if (active and recognizer) else None
    if recognizer is None:
        meal.recognition_status = RecognitionStatus.UNAVAILABLE
        meal.recognition_message = reason
        meal.recognition_is_mock = False
        meal.status = MealStatus.AWAITING_CONFIRMATION
        return

    if recognizer.runs_in_browser:
        reason = _browser_unavailable_reason(recognizer, client_scores)
        if reason is None:
            try:
                output = recognizer.recognize_scores(client_scores.scores, top_k=len(recognizer.class_labels))
            except ClientScoresError as exc:
                logger.warning("Rejected device scores for meal %s: %s", meal.id, exc)
                reason = NOTICE_DEVICE_SCORES_INVALID
        if reason is not None:
            meal.recognition_status = RecognitionStatus.UNAVAILABLE
            meal.recognition_message = reason
            meal.recognition_is_mock = False
            meal.status = MealStatus.AWAITING_CONFIRMATION
            return
        _store(db, meal, output)
        return

    try:
        output = recognizer.recognize(image_bytes, top_k=len(recognizer.class_labels))
    except Exception:
        logger.exception("Recognition failed for meal %s", meal.id)
        meal.recognition_status = RecognitionStatus.FAILED
        meal.recognition_message = "Recognition failed."
        meal.recognition_is_mock = recognizer.is_mock
        meal.status = MealStatus.FAILED  # the user can still select foods manually
        return
    _store(db, meal, output)


def _browser_unavailable_reason(recognizer, client_scores: ClientScores | None) -> str | None:
    if client_scores is None:
        return NOTICE_DEVICE_DID_NOT_RUN
    if client_scores.model_version != recognizer.version:
        return NOTICE_DEVICE_OLD_MODEL
    return None


def _store(db: Session, meal: MealRecord, output: RecognitionOutput) -> None:
    chosen = select_supported(db, output.scores, get_settings().ai_top_k)
    foods = food_service.foods_by_codes(db, [s.label for s in chosen])
    for rank, s in enumerate(chosen, start=1):
        db.add(RecognitionPrediction(meal_id=meal.id, food_id=foods[s.label].id, class_label=s.label,
                                     confidence=s.score, rank=rank, prediction_type=output.prediction_type,
                                     above_threshold=s.above_threshold, model_version_id=meal.model_version_id,
                                     model_version_label=output.model_version, is_mock=output.is_mock))
    meal.recognition_status = RecognitionStatus.COMPLETED
    meal.recognition_message = None
    meal.recognition_is_mock = output.is_mock
    meal.status = MealStatus.AWAITING_CONFIRMATION
    db.flush()
    db.expire(meal, ["predictions"])


def select_supported(db: Session, scores: list[LabelScore], top_k: int) -> list[LabelScore]:
    """Keep labels that map to available catalogue foods: the top-k, plus (multi-label models) any
    further food the model scored above its threshold."""
    foods = food_service.foods_by_codes(db, [s.label for s in scores])
    supported = []
    for s in scores:
        food = foods.get(s.label)
        if food is None:
            logger.warning("Model label '%s' is not in the food catalogue; skipped", s.label)
        elif food.is_available:
            supported.append(s)
    return supported[:top_k] + [s for s in supported[top_k:] if s.above_threshold]


def notices_for(meal: MealRecord) -> list[str]:
    status = meal.recognition_status
    if status == RecognitionStatus.UNAVAILABLE:
        if meal.recognition_message in (NOTICE_DEVICE_DID_NOT_RUN, NOTICE_DEVICE_OLD_MODEL,
                                        NOTICE_DEVICE_SCORES_INVALID):
            return [meal.recognition_message, NOTICE_UNAVAILABLE]
        return [NOTICE_UNAVAILABLE]
    if status == RecognitionStatus.FAILED:
        return [NOTICE_FAILED]
    if status != RecognitionStatus.COMPLETED:
        return []
    notices = []
    if meal.recognition_is_mock:
        notices.append(NOTICE_MOCK)
    if meal.predictions and meal.predictions[0].prediction_type == PredictionType.TOP_K:
        notices.append(NOTICE_SINGLE_LABEL)
    notices.append(NOTICE_CONFIRM)
    return notices


def task_type_label(meal: MealRecord) -> str | None:
    if not meal.predictions:
        return None
    return {PredictionType.TOP_K: ModelTaskType.SINGLE_LABEL.value,
            PredictionType.MULTI_LABEL: ModelTaskType.MULTI_LABEL.value,
            PredictionType.DETECTION: ModelTaskType.DETECTION.value}[meal.predictions[0].prediction_type]
