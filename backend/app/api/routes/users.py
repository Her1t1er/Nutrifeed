from __future__ import annotations

from fastapi import APIRouter

from app.core.dependencies import DB, CurrentUser
from app.schemas.common import ERROR_RESPONSES, Message
from app.schemas.user import ChangePasswordRequest, UserOut, UserUpdate
from app.services import auth_service

router = APIRouter(prefix="/users", tags=["Users"], responses=ERROR_RESPONSES)


@router.get("/me", response_model=UserOut)
def get_profile(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(body: UserUpdate, user: CurrentUser, db: DB):
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    db.commit()
    return user


@router.post("/me/change-password", response_model=Message)
def change_password(body: ChangePasswordRequest, user: CurrentUser, db: DB):
    """Changes the password and ends all sessions (log in again afterwards)."""
    auth_service.change_password(db, user, body.current_password, body.new_password)
    db.commit()
    return Message(message="Password changed. Please log in again.")


@router.post("/me/deactivate", response_model=Message)
def deactivate_account(user: CurrentUser, db: DB):
    """Deactivate your own account. Data is kept until deleted according to the retention policy."""
    auth_service.deactivate(db, user, actor=user)
    db.commit()
    return Message(message="Your account has been deactivated.")
