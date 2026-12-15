"""Administrator endpoints: users, food catalogue, dataset management, training jobs, models, audit log.
Every route requires the administrator role; sensitive operations are written to the audit log."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Query, Request, Response, status
from sqlalchemy import func, select

from app.ai.model_registry import registry
from app.api.presenters import food_out
from app.core.dependencies import DB, AdminUser
from app.core.errors import NotFound
from app.models.ai_model import DatasetVersion, TrainingJob
from app.models.audit import AuditLog
from app.models.consent import TrainingExample
from app.models.enums import TrainingExampleStatus, UserRole
from app.models.user import User
from app.schemas.admin import (
    ActiveModelOut, AuditLogOut, DatasetPrepareRequest, DatasetVersionOut, EvaluationIn, EvaluationOut,
    ModelRegisterIn, ModelVersionOut, TrainingExampleOut, TrainingJobIn, TrainingJobOut, TrainingJobUpdate,
)
from app.schemas.common import ERROR_RESPONSES, Page
from app.schemas.food import (
    DataSourceIn, DataSourceOut, FoodCategoryIn, FoodCategoryOut, FoodDetailOut, FoodIn, FoodNutritionOut,
    FoodOut, FoodUpdate, HouseholdMeasureIn, HouseholdMeasureOut, NutritionIn,
)
from app.schemas.user import AdminUserOut
from app.services import audit_service, auth_service, dataset_service, food_service, model_service
from app.utils.file_storage import get_storage
from app.workers import dataset_tasks, model_tasks

router = APIRouter(prefix="/admin", tags=["Administration"], responses=ERROR_RESPONSES)


# --- users -------------------------------------------------------------------------------

@router.get("/users", response_model=Page[AdminUserOut])
def list_users(_: AdminUser, db: DB, role: UserRole | None = None, limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0)):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(items=list(rows), total=total, limit=limit, offset=offset)


@router.post("/users/{user_id}/deactivate", response_model=AdminUserOut)
def deactivate_user(user_id: uuid.UUID, admin: AdminUser, db: DB):
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User not found.")
    auth_service.deactivate(db, user, actor=admin)
    db.commit()
    return user


@router.post("/users/{user_id}/activate", response_model=AdminUserOut)
def activate_user(user_id: uuid.UUID, admin: AdminUser, db: DB):
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User not found.")
    user.is_active, user.deactivated_at = True, None
    audit_service.record(db, admin, "user.activate", "user", user.id)
    db.commit()
    return user


# --- food catalogue ----------------------------------------------------------------------

@router.post("/food-categories", response_model=FoodCategoryOut, status_code=status.HTTP_201_CREATED,
             tags=["Catalogue administration"])
def create_category(body: FoodCategoryIn, admin: AdminUser, db: DB):
    cat = food_service.create_category(db, admin, **body.model_dump())
    db.commit()
    return cat


@router.get("/nutrition-sources", response_model=list[DataSourceOut], tags=["Catalogue administration"])
def list_sources(_: AdminUser, db: DB):
    return food_service.list_sources(db)


@router.post("/nutrition-sources", response_model=DataSourceOut, status_code=status.HTTP_201_CREATED,
             tags=["Catalogue administration"])
def create_source(body: DataSourceIn, admin: AdminUser, db: DB):
    src = food_service.create_source(db, admin, **body.model_dump())
    db.commit()
    return src


@router.get("/foods", response_model=list[FoodOut], tags=["Catalogue administration"])
def list_all_foods(_: AdminUser, db: DB):
    """Includes foods that are currently unavailable."""
    return [food_out(f) for f in food_service.list_foods(db, include_unavailable=True)]


@router.post("/foods", response_model=FoodDetailOut, status_code=status.HTTP_201_CREATED,
             tags=["Catalogue administration"])
def create_food(body: FoodIn, admin: AdminUser, db: DB):
    data = body.model_dump()
    food = food_service.create_food(db, admin, category_code=data.pop("category_code"), **data)
    db.commit()
    return food_out(food, detail=True)


@router.put("/foods/{food_id}", response_model=FoodDetailOut, tags=["Catalogue administration"])
def update_food(food_id: uuid.UUID, body: FoodUpdate, admin: AdminUser, db: DB):
    data = body.model_dump(exclude_unset=True)
    food = food_service.update_food(db, admin, food_id, category_code=data.pop("category_code", None), **data)
    db.commit()
    return food_out(food, detail=True)


@router.post("/foods/{food_id}/nutrition", response_model=FoodNutritionOut, status_code=status.HTTP_201_CREATED,
             tags=["Catalogue administration"])
def add_nutrition(food_id: uuid.UUID, body: NutritionIn, admin: AdminUser, db: DB):
    """Add verified composition data (per reference quantity). The previous record is kept for traceability."""
    info = food_service.add_nutrition(db, admin, food_id, **body.model_dump())
    db.commit()
    return FoodNutritionOut.model_validate(info, from_attributes=True)


@router.post("/foods/{food_id}/household-measures", response_model=HouseholdMeasureOut,
             status_code=status.HTTP_201_CREATED, tags=["Catalogue administration"])
def add_household_measure(food_id: uuid.UUID, body: HouseholdMeasureIn, admin: AdminUser, db: DB):
    m = food_service.add_household_measure(db, admin, food_id, **body.model_dump())
    db.commit()
    return m


# --- dataset management ------------------------------------------------------------------

def _example_out(ex: TrainingExample) -> TrainingExampleOut:
    return TrainingExampleOut(id=ex.id, consent_id=ex.consent_id, status=ex.status, labels=ex.labels,
                              review_reasons=ex.review_reasons, quality_metrics=ex.quality_metrics,
                              source_model_version_id=ex.source_model_version_id, has_image=bool(ex.storage_key),
                              created_at=ex.created_at, reviewed_at=ex.reviewed_at)


@router.get("/dataset/summary", response_model=dict[str, Any], tags=["Dataset management"])
def dataset_summary(_: AdminUser, db: DB):
    return dataset_service.summary(db)


@router.get("/dataset/examples", response_model=Page[TrainingExampleOut], tags=["Dataset management"])
def dataset_examples(_: AdminUser, db: DB, status: TrainingExampleStatus | None = None,
                     limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    rows, total = dataset_service.list_examples(db, status, limit, offset)
    return Page(items=[_example_out(e) for e in rows], total=total, limit=limit, offset=offset)


@router.get("/dataset/examples/{example_id}/image", response_class=Response, tags=["Dataset management"])
def dataset_example_image(example_id: uuid.UUID, admin: AdminUser, db: DB, request: Request):
    """View a consented training photo for review. Every access is audit-logged."""
    ex = db.get(TrainingExample, example_id)
    if ex is None or not ex.storage_key:
        raise NotFound("Training image not available.")
    data = get_storage().read(ex.storage_key)
    audit_service.record(db, admin, "dataset.example_image_view", "training_example", ex.id,
                         ip_address=request.client.host if request.client else None)
    db.commit()
    return Response(content=data, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/dataset/review", response_model=dict[str, int], tags=["Dataset management"])
def review_examples(admin: AdminUser, db: DB):
    """Run validation on examples awaiting review now (also runs hourly in the background)."""
    result = dataset_service.review_pending(db)
    audit_service.record(db, admin, "dataset.review", details=result)
    db.commit()
    return result


@router.post("/dataset/prepare", response_model=DatasetVersionOut, status_code=status.HTTP_202_ACCEPTED,
             tags=["Dataset management"])
def prepare_dataset(body: DatasetPrepareRequest, admin: AdminUser, db: DB):
    """Freeze eligible, consented, validated examples into a new dataset version (background job)."""
    dv = dataset_service.request_version(db, admin, body.version, body.label_set, body.notes)
    db.commit()
    dataset_tasks.build_dataset_version.delay(str(dv.id))
    db.refresh(dv)
    return dv


@router.get("/dataset/versions", response_model=list[DatasetVersionOut], tags=["Dataset management"])
def list_dataset_versions(_: AdminUser, db: DB):
    return list(db.scalars(select(DatasetVersion).order_by(DatasetVersion.created_at.desc())).all())


@router.get("/dataset/versions/{version_id}", response_model=DatasetVersionOut, tags=["Dataset management"])
def get_dataset_version(version_id: uuid.UUID, _: AdminUser, db: DB):
    dv = db.get(DatasetVersion, version_id)
    if dv is None:
        raise NotFound("Dataset version not found.")
    return dv


# --- training jobs -----------------------------------------------------------------------

@router.post("/training-jobs", response_model=TrainingJobOut, status_code=status.HTTP_202_ACCEPTED,
             tags=["Model management"])
def create_training_job(body: TrainingJobIn, admin: AdminUser, db: DB):
    """Prepare a job package for training OUTSIDE the API (e.g. Google Colab)."""
    job = model_service.create_training_job(db, admin, **body.model_dump())
    db.commit()
    model_tasks.prepare_training_job.delay(str(job.id))
    db.refresh(job)
    return job


@router.get("/training-jobs", response_model=list[TrainingJobOut], tags=["Model management"])
def list_training_jobs(_: AdminUser, db: DB):
    return list(db.scalars(select(TrainingJob).order_by(TrainingJob.created_at.desc())).all())


@router.patch("/training-jobs/{job_id}", response_model=TrainingJobOut, tags=["Model management"])
def update_training_job(job_id: uuid.UUID, body: TrainingJobUpdate, admin: AdminUser, db: DB):
    job = model_service.update_training_job(db, admin, job_id, body.status, body.notes)
    db.commit()
    return job


# --- models ------------------------------------------------------------------------------

@router.get("/models", response_model=list[ModelVersionOut], tags=["Model management"])
def list_models(_: AdminUser, db: DB):
    return model_service.list_models(db)


@router.get("/models/active", response_model=ActiveModelOut, tags=["Model management"])
def active_model(_: AdminUser, db: DB):
    st = registry.status(db)
    m = model_service.active(db)
    return ActiveModelOut(available=st.available, is_mock=st.is_mock, model_version=st.model_version,
                          model=ModelVersionOut.model_validate(m) if m else None, message=st.message)


@router.post("/models", response_model=ModelVersionOut, status_code=status.HTTP_201_CREATED,
             tags=["Model management"])
def register_model(body: ModelRegisterIn, admin: AdminUser, db: DB):
    """Register an exported model directory placed in MODEL_DIR (model.keras + model_config.json)."""
    m = model_service.register(db, admin, **body.model_dump())
    db.commit()
    return m


@router.get("/models/{model_id}/evaluation", response_model=list[EvaluationOut], tags=["Model management"])
def model_evaluations(model_id: uuid.UUID, _: AdminUser, db: DB):
    """Evaluation history of a model version (latest last)."""
    return model_service.get(db, model_id).evaluations


@router.post("/models/{model_id}/evaluation", response_model=EvaluationOut, status_code=status.HTTP_201_CREATED,
             tags=["Model management"])
def record_evaluation(model_id: uuid.UUID, body: EvaluationIn, admin: AdminUser, db: DB):
    """Record test-set metrics; the model is approved or rejected against the deployment criteria."""
    data = body.model_dump()
    dataset_version_id, notes = data.pop("dataset_version_id"), data.pop("notes")
    ev = model_service.record_evaluation(db, admin, model_id, metrics={k: v for k, v in data.items() if v is not None},
                                         dataset_version_id=dataset_version_id, notes=notes)
    db.commit()
    return ev


@router.post("/models/{model_id}/deploy", response_model=ModelVersionOut, tags=["Model management"])
def deploy_model(model_id: uuid.UUID, admin: AdminUser, db: DB):
    m = model_service.deploy(db, admin, model_id)
    db.commit()
    return m


@router.post("/models/{model_id}/rollback", response_model=ModelVersionOut, tags=["Model management"])
def rollback_model(model_id: uuid.UUID, admin: AdminUser, db: DB):
    """Re-activate a previously deployed version."""
    m = model_service.rollback(db, admin, model_id)
    db.commit()
    return m


# --- audit -------------------------------------------------------------------------------

@router.get("/audit-logs", response_model=Page[AuditLogOut], tags=["Administration"])
def audit_logs(_: AdminUser, db: DB, action: str | None = None, limit: int = Query(50, ge=1, le=200),
               offset: int = Query(0, ge=0)):
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(items=list(rows), total=total, limit=limit, offset=offset)
