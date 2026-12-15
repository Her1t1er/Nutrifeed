"""Password hashing (Argon2id), JWT access tokens and opaque refresh / reset tokens."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.errors import InvalidToken, TokenExpired

_hasher = PasswordHasher()  # Argon2id with library defaults (OWASP-compliant parameters)

ACCESS = "access"
IMAGE = "image"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


# A real hash, so a login with an unknown email spends the same time as one with a wrong password.
DUMMY_PASSWORD_HASH = _hasher.hash(secrets.token_urlsafe(16))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_jwt(subject: str, token_type: str, expires_in: timedelta, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = _now()
    # "iat_precise" lets session invalidation (tokens_valid_after) work at sub-second precision.
    payload = {"sub": subject, "type": token_type, "iat": int(now.timestamp()), "iat_precise": now.timestamp(),
               "exp": int((now + expires_in).timestamp()), "jti": uuid.uuid4().hex, **(extra or {})}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: uuid.UUID, role: str) -> tuple[str, int]:
    minutes = get_settings().access_token_expire_minutes
    return create_jwt(str(user_id), ACCESS, timedelta(minutes=minutes), {"role": role}), minutes * 60


def decode_jwt(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm],
                             options={"require": ["exp", "iat", "sub", "type"]})
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpired() from exc
    except jwt.PyJWTError as exc:
        raise InvalidToken() from exc
    if payload.get("type") != expected_type:
        raise InvalidToken()
    return payload


def new_opaque_token() -> tuple[str, str]:
    """Return (token, sha256 hex). Only the hash is persisted."""
    token = secrets.token_urlsafe(48)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
