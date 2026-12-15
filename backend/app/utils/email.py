"""Outgoing e-mail. The console backend only logs that a message was sent (development);
configure SMTP for real delivery."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("nutrifeed.email")


def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if settings.email_backend == "console":
        if settings.environment == "development":
            # Development convenience only: the body may contain a reset link.
            logger.info("[console e-mail] to=%s subject=%s\n%s", to, subject, body)
        else:
            logger.info("[console e-mail] message '%s' generated (not delivered: no SMTP configured)", subject)
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, subject
    msg.set_content(body)
    try:  # pragma: no cover - network
        with smtplib.SMTP(settings.smtp_host or "localhost", settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password or "")
            smtp.send_message(msg)
    except Exception:  # pragma: no cover
        logger.exception("Failed to send e-mail '%s'", subject)
