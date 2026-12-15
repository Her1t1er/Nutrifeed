from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import AccessLevel, Gender, UserRole


class ChildIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=100, description="Name or any identifier you prefer")
    date_of_birth: date
    gender: Gender | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date) -> date:
        today = date.today()
        if v > today:
            raise ValueError("date of birth cannot be in the future")
        if (today.year - v.year) > 18:
            raise ValueError("NutriFeed is for children aged 18 or younger")
        return v

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()


class ChildAge(BaseModel):
    months: int
    years: int
    remaining_months: int


class ChildOut(BaseModel):
    id: uuid.UUID
    display_name: str
    date_of_birth: date
    age: ChildAge
    gender: Gender | None
    notes: str | None
    is_active: bool
    is_owner: bool
    access_level: AccessLevel
    created_at: datetime
    updated_at: datetime


class AccessGrantIn(BaseModel):
    email: EmailStr
    access_level: AccessLevel = AccessLevel.VIEW


class AccessOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: EmailStr
    role: UserRole
    access_level: AccessLevel
    granted_at: datetime
