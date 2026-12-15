from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter

from app.core.dependencies import DB, CurrentUser
from app.core.permissions import is_admin
from app.schemas.common import ERROR_RESPONSES
from app.services import reporting_service

router = APIRouter(prefix="/reports", tags=["Reports"], responses=ERROR_RESPONSES)


@router.get("/summary", response_model=dict[str, Any])
def summary(user: CurrentUser, db: DB):
    """Your children's meal statistics, or aggregated platform statistics for administrators."""
    return reporting_service.admin_summary(db) if is_admin(user) else reporting_service.user_summary(db, user)


@router.get("/children/{child_id}", response_model=dict[str, Any])
def child_report(child_id: uuid.UUID, user: CurrentUser, db: DB, date_from: date | None = None,
                 date_to: date | None = None):
    return reporting_service.child_report(db, user, child_id, date_from, date_to)


@router.get("/children/{child_id}/trends", response_model=dict[str, Any])
def child_trends(child_id: uuid.UUID, user: CurrentUser, db: DB, period: Literal["day", "week"] = "week",
                 date_from: date | None = None, date_to: date | None = None):
    """Average per-meal estimates over time (meal-level estimates, not daily intake)."""
    return reporting_service.child_trends(db, user, child_id, period, date_from, date_to)
