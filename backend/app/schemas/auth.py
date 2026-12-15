from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import Language
from app.schemas.user import UserOut


def _password_strength(v: str) -> str:
    if v.strip() != v or len(set(v)) < 4:
        raise ValueError("choose a stronger password (no leading/trailing spaces, more varied characters)")
    if v.isdigit() or v.isalpha():
        raise ValueError("use a mix of letters and numbers or symbols")
    return v


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["parent", "teacher", "chw"]
    preferred_language: Language = Language.EN

    _pw = field_validator("password")(_password_strength)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")
    refresh_token: str
    user: UserOut


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=200)
    all_devices: bool = False


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)

    _pw = field_validator("new_password")(_password_strength)
