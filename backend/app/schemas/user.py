from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import Language, UserRole
from app.schemas.common import ORMModel


class UserOut(ORMModel):
    """Public view of a user. Never contains password hashes or tokens."""

    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: UserRole
    preferred_language: Language
    is_active: bool
    created_at: datetime


class AdminUserOut(UserOut):
    last_login_at: datetime | None
    deactivated_at: datetime | None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferred_language: Language | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
