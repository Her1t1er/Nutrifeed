"""Dataset management for continuous learning.

Only consented photos with user-confirmed labels that pass validation reach a dataset version:

1. review   - readability, size, brightness/sharpness, labels exist in the catalogue, labels complete,
              exact duplicates, conflicting labels between (near-)duplicates, consent still valid
2. group    - near-duplicate photos (perceptual hash distance) are grouped together
3. split    - each GROUP is assigned to train / validation / test by a stable hash, so duplicates and
              near-duplicates never end up in different splits (no leakage), also across dataset versions
4. export   - images + manifest.csv + labels.json under datasets/<version>/ for the external trainer

Training itself happens outside the API (see training/ and the training-job endpoints).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import uuid
from collections import Counter, defaultdict
from typing import Any

from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.database.base import utcnow
from app.models.ai_model import DatasetVersion, DatasetVersionExample
from app.models.consent import ImageConsent, TrainingExample
from app.models.enums import ConsentStatus, DatasetSplit, DatasetVersionStatus, TrainingExampleStatus
from app.models.food import FoodItem
from app.models.user import User
from app.services import audit_service
from app.utils.file_storage import DATASETS, get_storage
from app.utils.image_hashing import hamming, quality_metrics

logger = logging.getLogger("nutrifeed.dataset")


def export_image_key(version: str, split: str, example_id: uuid.UUID) -> str:
    return f"{DATASETS}/{version}/{split}/{example_id}.jpg"


# --- review --------------------------------------------------------------------------------

def _check_example(example: TrainingExample, valid_codes: set[str]) -> tuple[list[str], dict[str, Any]]:
    settings = get_settings()
    reasons: list[str] = []
    metrics: dict[str, Any] = {"labels_complete": example.quality_metrics.get("labels_complete", True)}
    if example.consent.status != ConsentStatus.GRANTED:
        return ["consent_not_granted"], metrics
    if not example.storage_key:
        return ["image_missing"], metrics
    try:
        data = get_storage().read(example.storage_key)
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            metrics.update(quality_metrics(img))
    except Exception:
        return ["unreadable_image"], metrics
    if hashlib.sha256(data).hexdigest() != example.sha256:
        reasons.append("integrity_check_failed")
    if min(metrics["width"], metrics["height"]) < settings.dataset_min_dimension:
        reasons.append("image_too_small")
    if not settings.dataset_min_brightness <= metrics["brightness"] <= settings.dataset_max_brightness:
        reasons.append("too_dark_or_too_bright")
    if metrics["sharpness"] < settings.dataset_min_sharpness:
        reasons.append("too_blurry")
    if not example.labels:
        reasons.append("no_labels")
    unknown = [lbl for lbl in example.labels if lbl not in valid_codes]
    if unknown:
        reasons.append("labels_not_in_catalogue")
    if not metrics["labels_complete"]:
        reasons.append("incomplete_labels")  # the plate had foods not in the catalogue
    return reasons, metrics


def review_pending(db: Session) -> dict[str, int]:
    """Validate examples awaiting review; mark them eligible or rejected (with reasons)."""
    valid_codes = set(db.scalars(select(FoodItem.code).where(FoodItem.is_available.is_(True))).all())
    pending = db.scalars(select(TrainingExample).where(
        TrainingExample.status == TrainingExampleStatus.PENDING_REVIEW)).all()
    result = Counter()
    now = utcnow()
    for ex in pending:
        reasons, metrics = _check_example(ex, valid_codes)
        ex.quality_metrics = metrics
        ex.review_reasons = reasons
        ex.reviewed_at = now
        ex.status = TrainingExampleStatus.REJECTED if reasons else TrainingExampleStatus.ELIGIBLE
        result[ex.status.value] += 1
    db.flush()
    _flag_duplicates_and_conflicts(db)
    return dict(result)


def _eligible(db: Session) -> list[TrainingExample]:
    return list(db.scalars(select(TrainingExample).join(ImageConsent).where(
        TrainingExample.status == TrainingExampleStatus.ELIGIBLE, ImageConsent.status == ConsentStatus.GRANTED,
        TrainingExample.storage_key.is_not(None)).order_by(TrainingExample.created_at, TrainingExample.id)).all())


def group_near_duplicates(examples: list[TrainingExample], max_distance: int) -> dict[uuid.UUID, str]:
    """Union-find over perceptual hashes. Returns example id -> stable group key. O(n^2); fine for
    tens of thousands of images - switch to a BK-tree/LSH index beyond that."""
    parent = list(range(len(examples)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(examples)):
        for j in range(i + 1, len(examples)):
            if (examples[i].sha256 == examples[j].sha256
                    or hamming(examples[i].perceptual_hash, examples[j].perceptual_hash) <= max_distance):
                parent[find(i)] = find(j)
    members: dict[int, list[int]] = defaultdict(list)
    for i in range(len(examples)):
        members[find(i)].append(i)
    out = {}
    for idx in members.values():
        key = min(examples[i].sha256 for i in idx)[:16]  # stable while the group's content is stable
        for i in idx:
            out[examples[i].id] = key
    return out


def _flag_duplicates_and_conflicts(db: Session) -> None:
    examples = _eligible(db)
    groups = group_near_duplicates(examples, get_settings().dataset_near_duplicate_distance)
    by_group: dict[str, list[TrainingExample]] = defaultdict(list)
    for ex in examples:
        by_group[groups[ex.id]].append(ex)
    for members in by_group.values():
        if len({tuple(m.labels) for m in members}) > 1:
            for m in members:  # the same food photo labelled differently: needs human review
                m.status, m.review_reasons = TrainingExampleStatus.REJECTED, ["conflicting_labels"]
            continue
        seen: set[str] = set()
        for m in members:
            if m.sha256 in seen:
                m.status, m.review_reasons = TrainingExampleStatus.REJECTED, ["exact_duplicate"]
            seen.add(m.sha256)
    db.flush()


def split_for_group(group_key: str) -> DatasetSplit:
    settings = get_settings()
    bucket = int(hashlib.sha256(group_key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    if bucket < settings.dataset_split_test:
        return DatasetSplit.TEST
    if bucket < settings.dataset_split_test + settings.dataset_split_validation:
        return DatasetSplit.VALIDATION
    return DatasetSplit.TRAIN


# --- dataset versions ----------------------------------------------------------------------

def request_version(db: Session, admin: User, version: str | None, label_set: list[str] | None,
                    notes: str | None) -> DatasetVersion:
    version = version or f"ds-{utcnow():%Y%m%d-%H%M%S}"
    if db.scalar(select(DatasetVersion.id).where(DatasetVersion.version == version)):
        raise Conflict("A dataset version with this name already exists.")
    if label_set is not None:
        known = set(db.scalars(select(FoodItem.code).where(FoodItem.code.in_(label_set))).all())
        missing = sorted(set(label_set) - known)
        if missing:
            raise ValidationFailed("Some labels are not in the food catalogue.", code="LABELS_NOT_IN_CATALOGUE",
                                   details={"missing_labels": missing})
    dv = DatasetVersion(version=version, status=DatasetVersionStatus.PREPARING, label_set=label_set or [],
                        counts={}, created_by_id=admin.id, notes=notes)
    db.add(dv)
    db.flush()
    audit_service.record(db, admin, "dataset.prepare", "dataset_version", dv.id, {"version": version})
    return dv


def build_version(db: Session, dataset_version_id: uuid.UUID) -> DatasetVersion:
    """Run review, then freeze eligible examples into the version and export files (background job)."""
    dv = db.get(DatasetVersion, dataset_version_id)
    if dv is None:
        raise NotFound("Dataset version not found.")
    review_pending(db)
    examples = _eligible(db)
    label_set = list(dv.label_set) or sorted({lbl for ex in examples for lbl in ex.labels})
    allowed = set(label_set)
    included = [ex for ex in examples if set(ex.labels) <= allowed]
    groups = group_near_duplicates(included, get_settings().dataset_near_duplicate_distance)

    storage = get_storage()
    rows, counts = [], Counter()
    label_counts: dict[str, Counter] = defaultdict(Counter)
    for ex in included:
        split = split_for_group(groups[ex.id])
        key = export_image_key(dv.version, split.value, ex.id)
        storage.copy(ex.storage_key, key, "image/jpeg")
        dv.examples.append(DatasetVersionExample(training_example_id=ex.id, split=split,
                                                 duplicate_group=groups[ex.id]))
        rows.append([str(ex.id), split.value, "|".join(ex.labels), f"{split.value}/{ex.id}.jpg", ex.sha256,
                     groups[ex.id]])
        counts[split.value] += 1
        for lbl in ex.labels:
            label_counts[split.value][lbl] += 1

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["example_id", "split", "labels", "file", "sha256", "duplicate_group"])
    writer.writerows(rows)
    manifest_key = f"{DATASETS}/{dv.version}/manifest.csv"
    storage.save(manifest_key, buf.getvalue().encode(), "text/csv")
    storage.save(f"{DATASETS}/{dv.version}/labels.json",
                 json.dumps({"dataset_version": dv.version, "labels": label_set}, indent=2).encode(),
                 "application/json")

    dv.label_set = label_set
    dv.manifest_key = manifest_key
    dv.counts = {"total": len(included), "by_split": dict(counts),
                 "labels_by_split": {k: dict(v) for k, v in label_counts.items()},
                 "excluded_outside_label_set": len(examples) - len(included),
                 "duplicate_groups": len(set(groups.values()))}
    dv.status = DatasetVersionStatus.READY
    dv.completed_at = utcnow()
    db.flush()
    return dv


def manifest_rows(db: Session, dv: DatasetVersion) -> list[list[str]]:
    """Current manifest rows for training: excludes examples whose consent was withdrawn."""
    members = db.scalars(select(DatasetVersionExample).where(
        DatasetVersionExample.dataset_version_id == dv.id, DatasetVersionExample.removed_at.is_(None))).all()
    out = []
    for m in members:
        ex = db.get(TrainingExample, m.training_example_id)
        if ex is None or ex.status == TrainingExampleStatus.WITHDRAWN:
            continue
        out.append([str(ex.id), m.split.value, "|".join(ex.labels), f"{m.split.value}/{ex.id}.jpg", ex.sha256,
                    m.duplicate_group])
    return out


def summary(db: Session) -> dict[str, Any]:
    consents = dict(db.execute(select(ImageConsent.status, func.count()).group_by(ImageConsent.status)).all())
    examples = dict(db.execute(select(TrainingExample.status, func.count()).group_by(TrainingExample.status)).all())
    eligible_labels = Counter(lbl for ex in _eligible(db) for lbl in ex.labels)
    versions = db.scalars(select(DatasetVersion).order_by(DatasetVersion.created_at)).all()
    return {
        "consents": {s.value: consents.get(s, 0) for s in ConsentStatus},
        "training_examples": {s.value: examples.get(s, 0) for s in TrainingExampleStatus},
        "eligible_label_distribution": dict(eligible_labels.most_common()),
        "dataset_versions": [{"id": v.id, "version": v.version, "status": v.status.value,
                              "total": (v.counts or {}).get("total"), "created_at": v.created_at} for v in versions],
    }


def list_examples(db: Session, status: TrainingExampleStatus | None, limit: int, offset: int):
    stmt = select(TrainingExample)
    if status:
        stmt = stmt.where(TrainingExample.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(TrainingExample.created_at.desc()).limit(limit).offset(offset)).all()
    return list(rows), total
