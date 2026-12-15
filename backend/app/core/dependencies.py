"""FastAPI dependencies: database session, current user, role checks."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, InvalidToken, PermissionDenied
from app.core.security import ACCESS, decode_jwt
from app.database.base import ensure_utc
from app.database.session import get_db
from app.models.enums import UserRole
from app.models.user import User

bearer = HTTPBearer(auto_error=False, description="JWT access token from /auth/login")

DB = Annotated[Session, Depends(get_db)]


def get_current_user(db: DB,
                     credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError()
    payload = decode_jwt(credentials.credentials, ACCESS)
    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, KeyError) as exc:
        raise InvalidToken() from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise InvalidToken()
    issued_at = float(payload.get("iat_precise", payload["iat"]))
    if user.tokens_valid_after and issued_at < ensure_utc(user.tokens_valid_after).timestamp():
        raise InvalidToken("This session has ended. Please log in again.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole):
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise PermissionDenied()
        return user

    return checker


AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
# Roles that work with children directly (everyone except platform administrators).
CareUser = Annotated[User, Depends(require_roles(UserRole.PARENT, UserRole.TEACHER, UserRole.CHW))]
