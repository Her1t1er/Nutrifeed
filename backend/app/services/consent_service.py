"""Explicit, separate and revocable consent to use a meal photo for improving food recognition.

* Consent is never inferred from using the app; it is asked per photo and recorded with a text version.
* Only the adult who registered the child (owner) can grant or withdraw it, and must attest that they are
  the child's parent/guardian or otherwise authorised to give it.
* Granting copies the photo into a separate training area together with the confirmed labels.
* Declining changes nothing about the meal analysis.
* Withdrawing deletes the training copy, removes it from dataset versions for all future training and
  records which dataset/model versions were affected so a retraining decision can be made.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, PermissionDenied, ValidationFailed
from app.database.base import utcnow
from app.models.ai_model import DatasetVersion, DatasetVersionExample, ModelVersion
from app.models.child import Child
from app.models.consent import ConsentWithdrawal, ImageConsent, TrainingExample
from app.models.enums import ConsentStatus, ModelStatus, TrainingExampleStatus
from app.models.meal import MealRecord
from app.models.user import User
from app.services import audit_service
from app.services.dataset_service import export_image_key
from app.utils.file_storage import TRAINING_IMAGES, get_storage

CONSENT_TEXT_VERSION = "2026-12-v1"
CONSENT_TEXT = {
    "en": ("May NutriFeed keep a copy of this meal photo, with the foods you confirmed, to help improve its food "
           "recognition? The photo will only be used to train and test NutriFeed's food recognition model. "
           "Saying no does not change your meal analysis. You can withdraw your permission at any time, and the "
           "training copy will then be deleted. Only agree if you are the child's parent or guardian, or are "
           "authorised to decide for the child."),
    "rw": ("NutriFeed yemerewe kubika kopi y'iyi foto y'ifunguro, hamwe n'ibiryo mwemeje, kugira ngo ifashe "
           "kunoza uburyo imenya ibiryo? Ifoto izakoreshwa gusa mu kwigisha no kugerageza uburyo NutriFeed imenya "
           "ibiryo. Kwanga ntibihindura isesengura ry'ifunguro ryanyu. Mushobora kwisubiraho igihe icyo ari cyo "
           "cyose, kopi yayo igasibwa. Mwemere gusa niba muri umubyeyi cyangwa umurera w'umwana, cyangwa mubifitiye "
           "uburenganzira."),
    "review_status": "Kinyarwanda text is a draft pending native-speaker and legal review.",
}


def _owner_only(db: Session, user: User, meal: MealRecord) -> None:
    child = db.get(Child, meal.child_id)
    if child is None or child.owner_id != user.id:
        raise PermissionDenied("Only the child's parent or guardian who registered the child can decide about "
                               "training consent.", code="CONSENT_NOT_ALLOWED")


def get_consent(meal: MealRecord) -> ImageConsent | None:
    return meal.consent


def set_consent(db: Session, user: User, meal: MealRecord, *, granted: bool, guardian_attested: bool) -> ImageConsent:
    _owner_only(db, user, meal)
    if granted and not guardian_attested:
        raise ValidationFailed("Please confirm that you are the child's parent/guardian or are authorised to "
                               "give this permission.", code="GUARDIAN_ATTESTATION_REQUIRED")
    if meal.image is None:
        raise Conflict("This meal has no photo.", code="IMAGE_NOT_FOUND")
    if meal.confirmed_at is None or not meal.confirmed_foods:
        raise Conflict("Confirm the foods in this meal before deciding about training consent.",
                       code="FOODS_NOT_CONFIRMED")

    consent = meal.consent
    now = utcnow()
    if consent is None:
        consent = ImageConsent(meal_id=meal.id, user_id=user.id, child_id=meal.child_id,
                               consent_text_version=CONSENT_TEXT_VERSION, status=ConsentStatus.DECLINED)
        db.add(consent)
        meal.consent = consent
    elif consent.status == ConsentStatus.GRANTED and granted:
        raise Conflict("Permission has already been given for this photo.", code="CONSENT_ALREADY_GRANTED")
    elif consent.status == ConsentStatus.GRANTED and not granted:
        raise Conflict("Permission was given for this photo. Use DELETE /consent to withdraw it.",
                       code="CONSENT_ALREADY_GRANTED")

    consent.user_id = user.id
    consent.consent_text_version = CONSENT_TEXT_VERSION
    consent.image_sha256 = meal.image.sha256
    consent.model_version_id = meal.model_version_id
    if granted:
        consent.status, consent.granted_at, consent.guardian_attested = ConsentStatus.GRANTED, now, True
        db.flush()
        _create_training_example(db, meal, consent)
        audit_service.record(db, user, "consent.grant", "meal", meal.id, {"consent_id": str(consent.id)})
    else:
        consent.status, consent.declined_at, consent.guardian_attested = ConsentStatus.DECLINED, now, guardian_attested
        audit_service.record(db, user, "consent.decline", "meal", meal.id)
    db.flush()
    return consent


def _create_training_example(db: Session, meal: MealRecord, consent: ImageConsent) -> TrainingExample:
    image = meal.image
    key = f"{TRAINING_IMAGES}/{uuid.uuid4().hex}.jpg"
    get_storage().copy(image.storage_key, key, image.content_type)
    example = TrainingExample(consent_id=consent.id, storage_key=key, sha256=image.sha256,
                              perceptual_hash=image.perceptual_hash, labels=_labels(meal),
                              source_model_version_id=meal.model_version_id,
                              status=TrainingExampleStatus.PENDING_REVIEW, review_reasons=[],
                              quality_metrics={"labels_complete": not meal.unsupported_foods})
    db.add(example)
    db.flush()
    return example


def _labels(meal: MealRecord) -> list[str]:
    return sorted(cf.food.code for cf in meal.confirmed_foods)


def sync_labels(db: Session, meal: MealRecord) -> None:
    """Keep the training labels in step when the user corrects the confirmed foods later."""
    consent = meal.consent
    if consent is None or consent.status != ConsentStatus.GRANTED or consent.active_example is None:
        return
    example = consent.active_example
    labels, complete = _labels(meal), not meal.unsupported_foods
    if labels != example.labels or complete != example.quality_metrics.get("labels_complete", True):
        example.labels = labels
        example.quality_metrics = {**example.quality_metrics, "labels_complete": complete}
        example.status = TrainingExampleStatus.PENDING_REVIEW  # needs re-validation
        example.review_reasons = []


def withdraw(db: Session, user: User, meal: MealRecord) -> tuple[ImageConsent, list[str]]:
    _owner_only(db, user, meal)
    consent = meal.consent
    if consent is None or consent.status != ConsentStatus.GRANTED:
        raise NotFound("There is no active training permission for this photo.", code="CONSENT_NOT_FOUND")
    keys = _withdraw(db, consent, user, reason="user_request")
    return consent, keys


def withdraw_for_meal(db: Session, meal: MealRecord, actor: User, reason: str) -> list[str]:
    """Called when a meal or its photo is deleted/replaced: the training copy must go too."""
    consent = meal.consent
    if consent is None or consent.status != ConsentStatus.GRANTED:
        return []
    return _withdraw(db, consent, actor, reason=reason)


def _withdraw(db: Session, consent: ImageConsent, actor: User, reason: str) -> list[str]:
    now = utcnow()
    consent.status, consent.withdrawn_at = ConsentStatus.WITHDRAWN, now
    keys: list[str] = []
    affected_datasets: set[uuid.UUID] = set()
    for example in consent.training_examples:
        if example.status == TrainingExampleStatus.WITHDRAWN and example.storage_key is None:
            continue
        example.status = TrainingExampleStatus.WITHDRAWN
        if example.storage_key:
            keys.append(example.storage_key)
            example.storage_key, example.deleted_at = None, now
        for member in db.scalars(select(DatasetVersionExample).where(
                DatasetVersionExample.training_example_id == example.id)).all():
            affected_datasets.add(member.dataset_version_id)
            if member.removed_at is None:
                member.removed_at = now
                # the exported copy inside the dataset version goes too
                keys.append(export_image_key(member.dataset_version.version, member.split.value, example.id))

    versions = db.scalars(select(DatasetVersion).where(DatasetVersion.id.in_(affected_datasets))).all() \
        if affected_datasets else []
    models = db.scalars(select(ModelVersion).where(ModelVersion.dataset_version_id.in_(affected_datasets))).all() \
        if affected_datasets else []
    retained = [m for m in models if m.status in (ModelStatus.ACTIVE, ModelStatus.RETIRED, ModelStatus.APPROVED)]
    withdrawal = ConsentWithdrawal(
        consent_id=consent.id, requested_by_id=actor.id, training_copy_deleted_at=now if keys else None,
        affected_dataset_versions=[v.version for v in versions],
        affected_model_versions=[{"id": str(m.id), "version": m.version, "status": m.status.value} for m in models],
        retraining_review_required=bool(retained), notes=reason)
    db.add(withdrawal)
    audit_service.record(db, actor, "consent.withdraw", "image_consent", consent.id,
                         {"reason": reason, "affected_dataset_versions": withdrawal.affected_dataset_versions,
                          "retraining_review_required": withdrawal.retraining_review_required})
    db.flush()
    return keys


def consent_summary(consent: ImageConsent | None) -> dict[str, Any]:
    if consent is None:
        return {"status": "not_asked"}
    example = consent.training_examples[-1] if consent.training_examples else None
    return {"status": consent.status.value, "granted_at": consent.granted_at, "declined_at": consent.declined_at,
            "withdrawn_at": consent.withdrawn_at, "consent_text_version": consent.consent_text_version,
            "training_example_status": example.status.value if example else None}
