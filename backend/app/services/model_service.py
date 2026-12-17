"""AI model management: registration, evaluation against predefined criteria, deployment and rollback,
plus coordination of training jobs that run outside the API."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.model_config import RUNTIME_BROWSER, ModelConfigError, load_model_config
from app.ai.model_loader import ModelLoadError
from app.ai.model_registry import registry
from app.core.config import get_settings
from app.core.errors import Conflict, ModelUnavailable, NotFound, ValidationFailed
from app.database.base import utcnow
from app.models.ai_model import DatasetVersion, ModelEvaluation, ModelVersion, TrainingJob
from app.models.enums import DatasetVersionStatus, ModelStatus, TrainingJobStatus
from app.models.user import User
from app.services import audit_service, dataset_service, food_service
from app.utils.file_storage import TRAINING_JOBS, get_storage


def get(db: Session, model_id: uuid.UUID) -> ModelVersion:
    m = db.get(ModelVersion, model_id)
    if m is None:
        raise NotFound("Model version not found.", code="MODEL_NOT_FOUND")
    return m


def list_models(db: Session) -> list[ModelVersion]:
    return list(db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())).all())


def active(db: Session) -> ModelVersion | None:
    return db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))


def _resolve_model_dir(artifact_path: str) -> Path:
    root = get_settings().model_dir.resolve()
    path = (root / artifact_path).resolve()
    if path != root and root not in path.parents:
        raise ValidationFailed("The model path must be inside MODEL_DIR.", code="INVALID_MODEL_PATH")
    if not path.is_dir():
        raise ValidationFailed("Model directory not found in MODEL_DIR.", code="INVALID_MODEL_PATH")
    return path


def _check_tfjs_model(model_file: Path, n_labels: int) -> None:
    """A TensorFlow.js model.json must list weight files that exist, and give one output per class label."""
    def bad(msg: str) -> ValidationFailed:
        return ValidationFailed(f"Invalid TensorFlow.js model: {msg}", code="INVALID_MODEL_FILE")

    try:
        spec = json.loads(model_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise bad("model.json is not valid JSON") from exc
    if spec.get("format") not in ("graph-model", "layers-model") or "weightsManifest" not in spec:
        raise bad("expected a graph-model or layers-model exported by the TensorFlow.js converter")
    missing = [p for group in spec["weightsManifest"] for p in group.get("paths", [])
               if not (model_file.parent / p).is_file()]
    if missing:
        raise bad(f"weight files not found: {', '.join(missing)}")
    outputs = (spec.get("signature") or {}).get("outputs") or {}
    for out in outputs.values():
        dims = (out.get("tensorShape") or {}).get("dim") or []
        size = int(dims[-1].get("size", -1)) if dims else -1
        if size not in (-1, n_labels):
            raise bad(f"the model gives {size} scores but model_config.json lists {n_labels} class labels")


def register(db: Session, admin: User, *, artifact_path: str, notes: str | None,
             dataset_version_id: uuid.UUID | None, training_job_id: uuid.UUID | None) -> ModelVersion:
    model_dir = _resolve_model_dir(artifact_path)
    try:
        config = load_model_config(model_dir)
    except ModelConfigError as exc:
        raise ValidationFailed(str(exc), code="INVALID_MODEL_CONFIG") from exc
    food_service.validate_label_set(db, config.class_labels)  # catalogue <-> model label compatibility
    if db.scalar(select(ModelVersion.id).where(ModelVersion.version == config.version)):
        raise Conflict("This model version is already registered.", code="MODEL_VERSION_EXISTS")
    model_file = model_dir / config.model_file
    sha = hashlib.sha256(model_file.read_bytes()).hexdigest() if model_file.is_file() else None
    if sha is None:
        raise ValidationFailed(f"Model file '{config.model_file}' not found.", code="INVALID_MODEL_PATH")
    if config.runtime == RUNTIME_BROWSER:
        _check_tfjs_model(model_file, len(config.class_labels))
    if dataset_version_id and db.get(DatasetVersion, dataset_version_id) is None:
        raise ValidationFailed("Unknown dataset version.")
    if training_job_id and db.get(TrainingJob, training_job_id) is None:
        raise ValidationFailed("Unknown training job.")
    m = ModelVersion(version=config.version, architecture=config.architecture, runtime=config.runtime,
                     task_type=config.task_type,
                     artifact_path=str(Path(artifact_path).as_posix()), artifact_sha256=sha,
                     class_labels=list(config.class_labels), input_size=config.input_size,
                     preprocessing=config.preprocessing, multi_label_threshold=config.multi_label_threshold,
                     status=ModelStatus.REGISTERED, is_active=False, dataset_version_id=dataset_version_id,
                     training_job_id=training_job_id, notes=notes)
    db.add(m)
    db.flush()
    if training_job_id:
        job = db.get(TrainingJob, training_job_id)
        job.result_model_version_id, job.status = m.id, TrainingJobStatus.COMPLETED
    audit_service.record(db, admin, "model.register", "model_version", m.id, {"version": m.version})
    return m


def criteria() -> dict[str, float]:
    s = get_settings()
    return {"min_top1_accuracy": s.model_deploy_min_top1_accuracy,
            "min_top3_accuracy": s.model_deploy_min_top3_accuracy,
            "max_regression_vs_active": s.model_deploy_max_regression}


def latest_passing(m: ModelVersion) -> ModelEvaluation | None:
    passing = [e for e in m.evaluations if e.passed]
    return passing[-1] if passing else None


def record_evaluation(db: Session, admin: User, model_id: uuid.UUID, *, metrics: dict[str, Any],
                      dataset_version_id: uuid.UUID | None, notes: str | None) -> ModelEvaluation:
    """Record held-out test metrics (computed by the training environment) and apply the deployment criteria."""
    m = get(db, model_id)
    c = criteria()
    reasons = []
    top1, top3 = metrics.get("top1_accuracy"), metrics.get("top3_accuracy")
    if top1 is None or top1 < c["min_top1_accuracy"]:
        reasons.append(f"top1_accuracy below {c['min_top1_accuracy']}")
    # A top-3 threshold of 0 means top-3 accuracy is not required (it may not have been measured).
    if c["min_top3_accuracy"] > 0 and (top3 is None or top3 < c["min_top3_accuracy"]):
        reasons.append(f"top3_accuracy below {c['min_top3_accuracy']}")
    current = active(db)
    compared = None
    if current and current.id != m.id:
        ref = latest_passing(current)
        if ref and ref.metrics.get("top1_accuracy") is not None and top1 is not None:
            compared = current.id
            if top1 < ref.metrics["top1_accuracy"] - c["max_regression_vs_active"]:
                reasons.append(f"top1_accuracy is worse than the active model ({ref.metrics['top1_accuracy']})")
    ev = ModelEvaluation(model_version_id=m.id, dataset_version_id=dataset_version_id, metrics=metrics,
                         criteria=c, compared_to_model_version_id=compared, passed=not reasons,
                         failure_reasons=reasons, recorded_by_id=admin.id, notes=notes)
    db.add(ev)
    if m.status in (ModelStatus.REGISTERED, ModelStatus.APPROVED, ModelStatus.REJECTED):
        m.status = ModelStatus.APPROVED if not reasons else ModelStatus.REJECTED
    db.flush()
    db.refresh(m)
    audit_service.record(db, admin, "model.evaluate", "model_version", m.id,
                         {"passed": ev.passed, "failure_reasons": reasons})
    return ev


def _activate(db: Session, admin: User, m: ModelVersion, action: str) -> ModelVersion:
    food_service.validate_label_set(db, list(m.class_labels))
    try:
        registry.check_loadable(m)
    except ModelLoadError as exc:
        raise ModelUnavailable(f"The model could not be loaded: {exc}", code="MODEL_LOAD_FAILED") from exc
    previous = active(db)
    if previous and previous.id != m.id:
        previous.is_active, previous.status = False, ModelStatus.RETIRED
        db.flush()
    m.is_active, m.status, m.deployed_at, m.deployed_by_id = True, ModelStatus.ACTIVE, utcnow(), admin.id
    db.flush()
    audit_service.record(db, admin, action, "model_version", m.id,
                         {"version": m.version, "previous": previous.version if previous else None})
    return m


def deploy(db: Session, admin: User, model_id: uuid.UUID) -> ModelVersion:
    m = get(db, model_id)
    if m.is_active:
        raise Conflict("This model version is already active.")
    if m.status != ModelStatus.APPROVED or latest_passing(m) is None:
        raise Conflict("Only models whose evaluation met the deployment criteria can be deployed.",
                       code="MODEL_NOT_APPROVED")
    return _activate(db, admin, m, "model.deploy")


def rollback(db: Session, admin: User, model_id: uuid.UUID) -> ModelVersion:
    """Re-activate a previously deployed (retired) version."""
    m = get(db, model_id)
    if m.is_active:
        raise Conflict("This model version is already active.")
    if m.status != ModelStatus.RETIRED or m.deployed_at is None:
        raise Conflict("Rollback is only possible to a version that was deployed before.",
                       code="MODEL_NOT_ROLLBACK_TARGET")
    return _activate(db, admin, m, "model.rollback")


# --- training jobs (executed outside the API) -----------------------------------------------

def create_training_job(db: Session, admin: User, *, dataset_version_id: uuid.UUID,
                        base_model_version_id: uuid.UUID | None, environment: str,
                        parameters: dict[str, Any], notes: str | None) -> TrainingJob:
    dv = db.get(DatasetVersion, dataset_version_id)
    if dv is None:
        raise NotFound("Dataset version not found.")
    if dv.status != DatasetVersionStatus.READY:
        raise Conflict("The dataset version is not ready.", code="DATASET_NOT_READY")
    if base_model_version_id:
        get(db, base_model_version_id)
    job = TrainingJob(dataset_version_id=dv.id, base_model_version_id=base_model_version_id,
                      status=TrainingJobStatus.PENDING, environment=environment, parameters=parameters, notes=notes,
                      requested_by_id=admin.id)
    db.add(job)
    db.flush()
    audit_service.record(db, admin, "training_job.create", "training_job", job.id, {"dataset": dv.version})
    return job


def prepare_job_package(db: Session, job_id: uuid.UUID) -> TrainingJob:
    """Write the job specification + a manifest that excludes withdrawn examples (background task)."""
    job = db.get(TrainingJob, job_id)
    if job is None:
        raise NotFound("Training job not found.")
    dv = db.get(DatasetVersion, job.dataset_version_id)
    rows = dataset_service.manifest_rows(db, dv)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["example_id", "split", "labels", "file", "sha256", "duplicate_group"])
    w.writerows(rows)
    storage = get_storage()
    base = f"{TRAINING_JOBS}/{job.id}"
    storage.save(f"{base}/manifest.csv", buf.getvalue().encode(), "text/csv")
    base_model = db.get(ModelVersion, job.base_model_version_id) if job.base_model_version_id else None
    spec = {
        "training_job_id": str(job.id), "dataset_version": dv.version, "labels": dv.label_set,
        "images_root": f"datasets/{dv.version}/", "manifest": f"{base}/manifest.csv",
        "examples": len(rows), "base_model_version": base_model.version if base_model else None,
        "architecture": "mobilenet_v2", "preprocessing": "mobilenet_v2", "input_size": 224,
        "parameters": job.parameters,
        "instructions": "Train with training/train_mobilenetv2.py, evaluate on the 'test' split, then register "
                        "the exported model and record its evaluation through the admin API.",
    }
    storage.save(f"{base}/job_spec.json", json.dumps(spec, indent=2).encode(), "application/json")
    job.job_spec_key = f"{base}/job_spec.json"
    job.status = TrainingJobStatus.AWAITING_EXTERNAL_TRAINING
    db.flush()
    return job


def update_training_job(db: Session, admin: User, job_id: uuid.UUID, status: TrainingJobStatus,
                        notes: str | None) -> TrainingJob:
    job = db.get(TrainingJob, job_id)
    if job is None:
        raise NotFound("Training job not found.")
    job.status = status
    if notes:
        job.notes = notes
    audit_service.record(db, admin, "training_job.update", "training_job", job.id, {"status": status.value})
    return job
