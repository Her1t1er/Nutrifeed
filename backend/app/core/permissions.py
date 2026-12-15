"""Authorization rules for child profiles and everything attached to them.

* The adult who registered a child (the owner) has full access and is the only one who can grant
  access to others or give training-image consent.
* Teachers, CHWs and other adults only see children they were explicitly granted access to.
* Administrators manage the platform (catalogue, models, datasets, users). They do NOT get implicit
  access to children's profiles or photos; they see aggregated statistics instead.
"""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, PermissionDenied
from app.models.child import Child, ChildAccessPermission
from app.models.enums import AccessLevel, UserRole
from app.models.user import User


def child_access_level(db: Session, user: User, child: Child) -> AccessLevel | None:
    if child.owner_id == user.id:
        return AccessLevel.MANAGE
    perm = db.scalar(select(ChildAccessPermission).where(
        ChildAccessPermission.child_id == child.id, ChildAccessPermission.user_id == user.id))
    return perm.access_level if perm else None


def get_child_for_user(db: Session, user: User, child_id: uuid.UUID, *, manage: bool = False,
                       include_inactive: bool = False) -> Child:
    """Load a child the user may access. Unauthorized and missing children both return 404,
    so the API never reveals whether a child ID exists."""
    child = db.get(Child, child_id)
    if child is None or (not child.is_active and not include_inactive):
        raise NotFound("Child profile not found.", code="CHILD_NOT_FOUND")
    level = child_access_level(db, user, child)
    if level is None:
        raise NotFound("Child profile not found.", code="CHILD_NOT_FOUND")
    if manage and level != AccessLevel.MANAGE:
        raise PermissionDenied("You can view this child's records but not change them.")
    return child


def accessible_child_ids_query(user: User):
    """SELECT of child IDs the user can at least view."""
    granted = select(ChildAccessPermission.child_id).where(ChildAccessPermission.user_id == user.id)
    return select(Child.id).where(Child.is_active.is_(True),
                                  or_(Child.owner_id == user.id, Child.id.in_(granted)))


def require_owner(child: Child, user: User, message: str) -> None:
    if child.owner_id != user.id:
        raise PermissionDenied(message)


def is_admin(user: User) -> bool:
    return user.role == UserRole.ADMIN
