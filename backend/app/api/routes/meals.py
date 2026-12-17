"""Meal upload + AI recognition, meal history, and photo access."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError as PydanticValidationError

from app.api.presenters import meal_detail_out, meal_summary_out, recognition_out
from app.core.config import get_settings
from app.core.dependencies import DB, CurrentUser, bearer, get_current_user
from app.core.errors import AuthenticationError, NotFound, ValidationFailed
from app.core.rate_limit import rate_limit
from app.models.enums import Language, MealStatus, MealType
from app.models.user import User
from app.schemas.common import ERROR_RESPONSES, Page
from app.schemas.meal import MealDetailOut, MealSummaryOut
from app.schemas.recognition import ClientPredictionsIn, RecognitionOut
from app.services import image_service, meal_service, recognition_service

router = APIRouter(prefix="/meals", tags=["Meals"], responses=ERROR_RESPONSES)
upload_limit = Depends(rate_limit("upload", "rate_limit_upload"))


CLIENT_PREDICTIONS_HELP = ("Optional JSON from a food recognition model that ran in the app: "
                           '{"model_version": "...", "scores": [one score per class label]}')


def parse_client_predictions(raw: str | None) -> recognition_service.ClientScores | None:
    if not raw:
        return None
    if len(raw) > 20_000:
        raise ValidationFailed("client_predictions is too large.", code="INVALID_CLIENT_PREDICTIONS")
    try:
        body = ClientPredictionsIn.model_validate_json(raw)
    except PydanticValidationError as exc:
        raise ValidationFailed("client_predictions is not valid.", code="INVALID_CLIENT_PREDICTIONS") from exc
    return recognition_service.ClientScores(model_version=body.model_version, scores=body.scores)


def read_upload(file: UploadFile) -> bytes:
    # Read at most limit+1 bytes so oversized uploads are rejected without buffering them fully.
    return file.file.read(get_settings().max_upload_bytes + 1)


def lang_for(user: User, lang: Language | None) -> str:
    return (lang or user.preferred_language).value


@router.post("/analyze", response_model=RecognitionOut, status_code=status.HTTP_201_CREATED,
             dependencies=[upload_limit],
             responses={413: {"description": "File too large"}, 415: {"description": "Unsupported image format"}})
def analyze_meal(user: CurrentUser, db: DB,
                 image: UploadFile = File(..., description="Meal photo (JPEG or PNG)"),
                 child_id: uuid.UUID = Form(...), meal_type: MealType = Form(MealType.LUNCH),
                 meal_date: datetime | None = Form(None),
                 client_predictions: str | None = Form(None, description=CLIENT_PREDICTIONS_HELP)):
    """Upload a meal photo for a child and get the top AI food suggestions.

    The suggestions must be confirmed (``POST /meals/{id}/confirm``) before any nutrition analysis.
    If no model is available the meal is still created and the user selects foods from the catalogue."""
    client_scores = parse_client_predictions(client_predictions)
    meal = meal_service.analyze_upload(db, user, child_id=child_id, meal_type=meal_type, meal_date=meal_date,
                                       data=read_upload(image), filename=image.filename,
                                       content_type=image.content_type, client_scores=client_scores)
    db.commit()
    return recognition_out(meal, user)


@router.get("", response_model=Page[MealSummaryOut])
def list_meals(user: CurrentUser, db: DB, child_id: uuid.UUID | None = None, date_from: date | None = None,
               date_to: date | None = None, status: MealStatus | None = None,
               limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    """Meal history for the children you can access, newest first."""
    rows, total = meal_service.list_for_user(db, user, child_id=child_id, date_from=date_from, date_to=date_to,
                                             status=status, limit=limit, offset=offset)
    return Page(items=[meal_summary_out(m, user) for m in rows], total=total, limit=limit, offset=offset)


@router.get("/{meal_id}", response_model=MealDetailOut)
def get_meal(meal_id: uuid.UUID, user: CurrentUser, db: DB, lang: Language | None = None):
    """Full meal record: AI predictions, confirmed foods, portions, nutrition, classification,
    recommendations, model version and consent status."""
    meal = meal_service.get_for_user(db, user, meal_id)
    return meal_detail_out(meal, user, lang_for(user, lang))


@router.delete("/{meal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meal(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    """Delete the meal record and its photo. A training copy (if consented) is withdrawn and deleted too."""
    keys = meal_service.delete_meal(db, user, meal_id)
    db.commit()
    image_service.delete_files(keys)


@router.get("/{meal_id}/image", response_class=Response,
            responses={200: {"content": {"image/jpeg": {}}, "description": "The meal photo"}})
def get_meal_image(meal_id: uuid.UUID, db: DB,
                   credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
                   token: str | None = Query(None, description="Short-lived signed token from image_url")):
    """Serve the photo to an authorised user (Bearer token, or the signed ``image_url`` from the meal)."""
    if credentials is not None:
        user = get_current_user(db, credentials)
    elif token:
        user = db.get(User, image_service.user_id_from_image_token(token, meal_id))
        if user is None or not user.is_active:
            raise AuthenticationError()
    else:
        raise AuthenticationError()
    meal = meal_service.get_for_user(db, user, meal_id)
    if meal.image is None:
        raise NotFound("This meal has no photo.", code="IMAGE_NOT_FOUND")
    data = image_service.read_image(meal.image)
    return Response(content=data, media_type=meal.image.content_type,
                    headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline"})


@router.put("/{meal_id}/image", response_model=RecognitionOut, dependencies=[upload_limit])
def replace_meal_image(meal_id: uuid.UUID, user: CurrentUser, db: DB,
                       image: UploadFile = File(..., description="New meal photo (JPEG or PNG)"),
                       client_predictions: str | None = Form(None, description=CLIENT_PREDICTIONS_HELP)):
    """Replace the photo. Recognition runs again and earlier confirmations are cleared."""
    client_scores = parse_client_predictions(client_predictions)
    meal, keys = meal_service.replace_image(db, user, meal_id, data=read_upload(image), filename=image.filename,
                                            content_type=image.content_type, client_scores=client_scores)
    db.commit()
    image_service.delete_files(keys)
    return recognition_out(meal, user)


@router.delete("/{meal_id}/image", status_code=status.HTTP_204_NO_CONTENT)
def delete_meal_image(meal_id: uuid.UUID, user: CurrentUser, db: DB):
    """Delete only the photo; confirmed foods and nutrition results are kept."""
    keys = meal_service.delete_image(db, user, meal_id)
    db.commit()
    image_service.delete_files(keys)
