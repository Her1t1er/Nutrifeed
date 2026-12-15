from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.core.dependencies import DB, CurrentUser
from app.core.rate_limit import rate_limit
from app.models.enums import UserRole
from app.schemas.auth import (
    ForgotPasswordRequest, LoginRequest, LogoutRequest, RefreshRequest, RegisterRequest, ResetPasswordRequest,
    TokenResponse,
)
from app.schemas.common import ERROR_RESPONSES, Message
from app.schemas.user import UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"], responses=ERROR_RESPONSES)
auth_limit = Depends(rate_limit("auth", "rate_limit_auth"))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[auth_limit])
def register(body: RegisterRequest, db: DB):
    """Create a parent, teacher or community health worker account and log in."""
    user = auth_service.register(db, full_name=body.full_name, email=body.email, password=body.password,
                                 role=UserRole(body.role), preferred_language=body.preferred_language)
    tokens = auth_service.issue_tokens(db, user)
    db.commit()
    return tokens


@router.post("/login", response_model=TokenResponse, dependencies=[auth_limit])
def login(body: LoginRequest, db: DB):
    user = auth_service.authenticate(db, body.email, body.password)
    tokens = auth_service.issue_tokens(db, user)
    db.commit()
    return tokens


@router.post("/refresh", response_model=TokenResponse, dependencies=[auth_limit])
def refresh(body: RefreshRequest, db: DB):
    """Exchange a refresh token for new tokens. Refresh tokens are single-use (rotated)."""
    tokens = auth_service.refresh(db, body.refresh_token)
    db.commit()
    return tokens


@router.post("/logout", response_model=Message)
def logout(body: LogoutRequest, user: CurrentUser, db: DB):
    """Revoke the given refresh token, or every session with ``all_devices``."""
    auth_service.logout(db, user, body.refresh_token, body.all_devices)
    db.commit()
    return Message(message="Logged out.")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post("/forgot-password", response_model=Message, status_code=status.HTTP_202_ACCEPTED,
             dependencies=[auth_limit])
def forgot_password(body: ForgotPasswordRequest, db: DB):
    auth_service.request_password_reset(db, body.email)
    db.commit()
    return Message(message="If an account exists for this email address, a reset link has been sent.")


@router.post("/reset-password", response_model=Message, dependencies=[auth_limit])
def reset_password(body: ResetPasswordRequest, db: DB):
    auth_service.reset_password(db, body.token, body.new_password)
    db.commit()
    return Message(message="Your password has been changed. Please log in.")
