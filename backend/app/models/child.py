"""Child profiles and the explicit access grants given by the adult who registered the child."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import AccessLevel, Gender
from app.models.user import User


class Child(Base, UUIDPrimaryKey, Timestamps):
    __tablename__ = "children"

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    display_name: Mapped[str] = mapped_column(String(100))
    date_of_birth: Mapped[date] = mapped_column(Date)
    gender: Mapped[Gender | None] = mapped_column(str_enum(Gender, "gender"))
    notes: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    access_permissions: Mapped[list[ChildAccessPermission]] = relationship(
        back_populates="child", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ChildAccessPermission.created_at")


class ChildAccessPermission(Base, UUIDPrimaryKey, CreatedAt):
    __tablename__ = "child_access_permissions"
    __table_args__ = (UniqueConstraint("child_id", "user_id", name="child_user"),)

    child_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    access_level: Mapped[AccessLevel] = mapped_column(str_enum(AccessLevel, "access_level"), default=AccessLevel.VIEW)
    granted_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    child: Mapped[Child] = relationship(back_populates="access_permissions")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
