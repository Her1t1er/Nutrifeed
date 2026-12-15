"""Registration, login, token refresh/rotation, logout, password reset and account deactivation."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, InvalidCredentials, InvalidToken, PermissionDenied, ValidationFailed
from app.core.security import (
    DUMMY_PASSWORD_HASH, create_access_token, hash_password, hash_token, needs_rehash, new_opaque_token,
    verify_password,
)
from app.database.base import ensure_utc, utcnow
from app.models.enums import Language, UserRole
from app.models.user import PasswordResetToken, RefreshToken, User
from app.services import audit_service
from app.utils.email import send_email


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register(db: Session, *, full_name: str, email: str, password: str, role: UserRole,
             preferred_language: Language) -> User:
    if role == UserRole.ADMIN:
        raise PermissionDenied("Administrator accounts cannot be self-registered.")
    email = normalize_email(email)
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email address already exists.", code="EMAIL_TAKEN")
    user = User(full_name=full_name.strip(), email=email, password_hash=hash_password(password), role=role,
                preferred_language=preferred_language)
    db.add(user)
    db.flush()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        verify_password(password, DUMMY_PASSWORD_HASH)  # equalise timing
        raise InvalidCredentials()
    if not verify_password(password, user.password_hash):
        raise InvalidCredentials()
    if not user.is_active:
        raise InvalidCredentials("This account has been deactivated.", code="ACCOUNT_DEACTIVATED")
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = utcnow()
    return user


def issue_tokens(db: Session, user: User) -> dict:
    access, expires_in = create_access_token(user.id, user.role.value)
    refresh, refresh_hash = new_opaque_token()
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash,
                        expires_at=utcnow() + timedelta(days=get_settings().refresh_token_expire_days)))
    db.flush()
    return {"access_token": access, "token_type": "bearer", "expires_in": expires_in,
            "refresh_token": refresh, "user": user}


def refresh(db: Session, refresh_token: str) -> dict:
    """Rotate a refresh token. Re-using an already-rotated token revokes every session of that user."""
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if row is None:
        raise InvalidToken("The refresh token is invalid.")
    if row.revoked_at is not None:
        revoke_all(db, row.user_id)
        db.commit()
        raise InvalidToken("The refresh token has already been used. Please log in again.")
    if ensure_utc(row.expires_at) <= utcnow():
        raise InvalidToken("The refresh token has expired. Please log in again.", code="TOKEN_EXPIRED")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise InvalidToken()
    tokens = issue_tokens(db, user)
    row.revoked_at = utcnow()
    row.replaced_by_id = db.scalar(select(RefreshToken.id).where(
        RefreshToken.token_hash == hash_token(tokens["refresh_token"])))
    return tokens


def revoke_all(db: Session, user_id) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=utcnow()))


def logout(db: Session, user: User, refresh_token: str | None, all_devices: bool) -> None:
    if all_devices:
        revoke_all(db, user.id)
        user.tokens_valid_after = utcnow()  # also invalidates outstanding access tokens
        return
    if refresh_token:
        row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token),
                                                   RefreshToken.user_id == user.id))
        if row and row.revoked_at is None:
            row.revoked_at = utcnow()


def request_password_reset(db: Session, email: str) -> None:
    """Always behaves the same whether or not the address is registered (no account enumeration)."""
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None or not user.is_active:
        return
    token, token_hash = new_opaque_token()
    db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash,
                              expires_at=utcnow() + timedelta(minutes=settings.password_reset_expire_minutes)))
    db.flush()
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
    body = (f"Hello {user.full_name},\n\nUse this link to choose a new NutriFeed password. It expires in "
            f"{settings.password_reset_expire_minutes} minutes:\n{link}\n\n"
            "If you did not ask for this, you can ignore this e-mail.")
    send_email(user.email, "Reset your NutriFeed password", body)


def reset_password(db: Session, token: str, new_password: str) -> None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if row is None or row.used_at is not None or ensure_utc(row.expires_at) <= utcnow():
        raise ValidationFailed("This password reset link is invalid or has expired.", code="INVALID_RESET_TOKEN")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise ValidationFailed("This password reset link is invalid or has expired.", code="INVALID_RESET_TOKEN")
    row.used_at = utcnow()
    _set_password(db, user, new_password)
    audit_service.record(db, user, "auth.password_reset", "user", user.id)


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise InvalidCredentials("The current password is incorrect.")
    _set_password(db, user, new_password)


def _set_password(db: Session, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    user.tokens_valid_after = utcnow()
    revoke_all(db, user.id)


def deactivate(db: Session, user: User, actor: User) -> None:
    user.is_active = False
    user.deactivated_at = utcnow()
    user.tokens_valid_after = utcnow()
    revoke_all(db, user.id)
    audit_service.record(db, actor, "user.deactivate", "user", user.id)
