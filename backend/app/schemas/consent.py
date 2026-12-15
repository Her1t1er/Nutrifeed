from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ConsentRequest(BaseModel):
    granted: bool = Field(description="true = allow this photo to be used to improve food recognition")
    guardian_attestation: bool = Field(
        default=False, description="Required when granting: the user is the child's parent/guardian or authorised")


class ConsentOut(BaseModel):
    meal_id: uuid.UUID
    status: str = Field(description="not_asked | granted | declined | withdrawn")
    granted_at: datetime | None = None
    declined_at: datetime | None = None
    withdrawn_at: datetime | None = None
    consent_text_version: str | None = None
    training_example_status: str | None = None


class ConsentTextOut(BaseModel):
    version: str
    en: str
    rw: str
    review_status: str
