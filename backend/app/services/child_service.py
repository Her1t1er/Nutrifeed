"""Child profiles and explicit access grants for teachers / community health workers."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import accessible_child_ids_query, child_access_level, get_child_for_user, require_owner
from app.database.base import utcnow
from app.models.child import Child, ChildAccessPermission
from app.models.enums import AccessLevel, UserRole
from app.models.user import User
from app.services import audit_service


def age_in_months(dob: date, on: date | None = None) -> int:
    on = on or date.today()
    months = (on.year - dob.year) * 12 + (on.month - dob.month)
    if on.day < dob.day:
        months -= 1
    return max(months, 0)


def create(db: Session, owner: User, *, display_name: str, date_of_birth: date, gender, notes: str | None) -> Child:
    child = Child(owner_id=owner.id, display_name=display_name.strip(), date_of_birth=date_of_birth,
                  gender=gender, notes=notes)
    db.add(child)
    db.flush()
    return child


def list_for_user(db: Session, user: User, limit: int, offset: int) -> tuple[list[Child], int]:
    ids = accessible_child_ids_query(user)
    total = db.scalar(select(func.count()).select_from(ids.subquery())) or 0
    rows = db.scalars(select(Child).where(Child.id.in_(ids)).order_by(Child.display_name, Child.id)
                      .limit(limit).offset(offset)).all()
    return list(rows), total


def update(db: Session, user: User, child_id: uuid.UUID, *, display_name: str, date_of_birth: date, gender,
           notes: str | None) -> Child:
    child = get_child_for_user(db, user, child_id, manage=True)
    child.display_name, child.date_of_birth, child.gender, child.notes = display_name.strip(), date_of_birth, gender, notes
    return child


def delete(db: Session, user: User, child_id: uuid.UUID, permanent: bool) -> list[str]:
    """Deactivate (default; meal history kept) or permanently delete with all meals and photos.
    Returns storage keys to delete once the transaction has committed."""
    child = get_child_for_user(db, user, child_id, manage=True)
    require_owner(child, user, "Only the adult who registered this child can remove the profile.")
    if permanent:
        from app.services import meal_service  # local import: meal_service depends on this module
        keys = meal_service.delete_all_for_child(db, user, child)
        audit_service.record(db, user, "child.delete_permanent", "child", child.id)
        db.delete(child)
        return keys
    child.is_active = False
    child.deactivated_at = utcnow()
    audit_service.record(db, user, "child.deactivate", "child", child.id)
    return []


def access_level(db: Session, user: User, child: Child) -> AccessLevel | None:
    return child_access_level(db, user, child)


# --- access grants -----------------------------------------------------------------------

def list_access(db: Session, user: User, child_id: uuid.UUID) -> list[ChildAccessPermission]:
    child = get_child_for_user(db, user, child_id)
    require_owner(child, user, "Only the adult who registered this child can see who has access.")
    return list(child.access_permissions)


def grant_access(db: Session, owner: User, child_id: uuid.UUID, email: str, level: AccessLevel) -> ChildAccessPermission:
    child = get_child_for_user(db, owner, child_id)
    require_owner(child, owner, "Only the adult who registered this child can share access.")
    grantee = db.scalar(select(User).where(User.email == email.strip().lower(), User.is_active.is_(True)))
    if grantee is None:
        raise NotFound("No active NutriFeed account uses this email address.", code="USER_NOT_FOUND")
    if grantee.id == owner.id:
        raise ValidationFailed("You already have full access to this child.")
    if grantee.role == UserRole.ADMIN:
        raise ValidationFailed("Administrator accounts cannot be given access to child profiles.")
    perm = db.scalar(select(ChildAccessPermission).where(ChildAccessPermission.child_id == child.id,
                                                         ChildAccessPermission.user_id == grantee.id))
    if perm:
        if perm.access_level == level:
            raise Conflict("This person already has this access.")
        perm.access_level = level
    else:
        perm = ChildAccessPermission(child_id=child.id, user_id=grantee.id, access_level=level,
                                     granted_by_id=owner.id)
        db.add(perm)
    audit_service.record(db, owner, "child.access_grant", "child", child.id,
                         {"grantee_id": str(grantee.id), "access_level": level.value})
    db.flush()
    return perm


def revoke_access(db: Session, owner: User, child_id: uuid.UUID, user_id: uuid.UUID) -> None:
    child = get_child_for_user(db, owner, child_id)
    require_owner(child, owner, "Only the adult who registered this child can change access.")
    perm = db.scalar(select(ChildAccessPermission).where(ChildAccessPermission.child_id == child.id,
                                                         ChildAccessPermission.user_id == user_id))
    if perm is None:
        raise NotFound("This person does not have access to the child.")
    db.delete(perm)
    audit_service.record(db, owner, "child.access_revoke", "child", child.id, {"grantee_id": str(user_id)})
