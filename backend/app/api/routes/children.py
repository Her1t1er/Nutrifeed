from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status

from app.api.presenters import child_out
from app.core.dependencies import DB, CareUser, CurrentUser
from app.core.permissions import get_child_for_user
from app.schemas.child import AccessGrantIn, AccessOut, ChildIn, ChildOut
from app.schemas.common import ERROR_RESPONSES, Page
from app.services import child_service, image_service

router = APIRouter(prefix="/children", tags=["Child profiles"], responses=ERROR_RESPONSES)


@router.post("", response_model=ChildOut, status_code=status.HTTP_201_CREATED)
def create_child(body: ChildIn, user: CareUser, db: DB):
    child = child_service.create(db, user, **body.model_dump())
    db.commit()
    return child_out(db, user, child)


@router.get("", response_model=Page[ChildOut])
def list_children(user: CurrentUser, db: DB, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    """Children you registered or were explicitly given access to."""
    rows, total = child_service.list_for_user(db, user, limit, offset)
    return Page(items=[child_out(db, user, c) for c in rows], total=total, limit=limit, offset=offset)


@router.get("/{child_id}", response_model=ChildOut)
def get_child(child_id: uuid.UUID, user: CurrentUser, db: DB):
    return child_out(db, user, get_child_for_user(db, user, child_id))


@router.put("/{child_id}", response_model=ChildOut)
def update_child(child_id: uuid.UUID, body: ChildIn, user: CurrentUser, db: DB):
    child = child_service.update(db, user, child_id, **body.model_dump())
    db.commit()
    return child_out(db, user, child)


@router.delete("/{child_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_child(child_id: uuid.UUID, user: CurrentUser, db: DB,
                 permanent: bool = Query(False, description="Also delete all meals and photos permanently")):
    """Deactivate a child profile (default) or delete it permanently with all meal records and photos."""
    keys = child_service.delete(db, user, child_id, permanent)
    db.commit()
    image_service.delete_files(keys)


@router.get("/{child_id}/access", response_model=list[AccessOut], tags=["Child access"])
def list_access(child_id: uuid.UUID, user: CurrentUser, db: DB):
    return [AccessOut(user_id=p.user_id, full_name=p.user.full_name, email=p.user.email, role=p.user.role,
                      access_level=p.access_level, granted_at=p.created_at)
            for p in child_service.list_access(db, user, child_id)]


@router.post("/{child_id}/access", response_model=AccessOut, status_code=status.HTTP_201_CREATED,
             tags=["Child access"])
def grant_access(child_id: uuid.UUID, body: AccessGrantIn, user: CurrentUser, db: DB):
    """Give a teacher, community health worker or another adult access to this child."""
    p = child_service.grant_access(db, user, child_id, body.email, body.access_level)
    db.commit()
    return AccessOut(user_id=p.user_id, full_name=p.user.full_name, email=p.user.email, role=p.user.role,
                     access_level=p.access_level, granted_at=p.created_at)


@router.delete("/{child_id}/access/{user_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Child access"])
def revoke_access(child_id: uuid.UUID, user_id: uuid.UUID, user: CurrentUser, db: DB):
    child_service.revoke_access(db, user, child_id, user_id)
    db.commit()
