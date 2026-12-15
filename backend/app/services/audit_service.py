from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User

logger = logging.getLogger("nutrifeed.audit")


def record(db: Session, actor: User | None, action: str, target_type: str | None = None,
           target_id: uuid.UUID | str | None = None, details: dict[str, Any] | None = None,
           ip_address: str | None = None) -> None:
    """Add an audit entry to the current transaction (committed together with the change it describes)."""
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, target_type=target_type,
                    target_id=str(target_id) if target_id else None, details=details or {}, ip_address=ip_address))
    logger.info("audit action=%s actor=%s target=%s:%s", action, actor.id if actor else None, target_type, target_id)
