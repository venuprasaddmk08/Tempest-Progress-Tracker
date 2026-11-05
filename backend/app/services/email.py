"""
app/services/email.py
─────────────────────
Email delivery abstraction with development/test in-memory sink.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from app.core.config import settings

log = logging.getLogger("tempest.email")

# In-memory mailbox for tests and local development inspection
outbox: List[dict] = []


def clear_outbox() -> None:
    """Clear captured emails in outbox."""
    outbox.clear()


async def send_email(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
) -> bool:
    """
    Send email or route to in-memory development sink.
    Does not raise exceptions on send errors, returns boolean success.
    """
    email_record = {
        "to": to_email,
        "subject": subject,
        "body_text": body_text,
        "body_html": body_html,
    }
    outbox.append(email_record)

    if settings.APP_ENV in ("development", "test"):
        log.info(f"[DEV MAIL SINK] To: {to_email} | Subject: {subject}")
        return True

    # Production SMTP delivery
    try:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.MAIL_FROM or settings.MAIL_USERNAME
        msg["To"] = to_email

        msg.attach(MIMEText(body_text, "plain"))
        if body_html:
            msg.attach(MIMEText(body_html, "html"))

        with smtplib.SMTP(settings.MAIL_HOST, settings.MAIL_PORT) as server:
            if settings.MAIL_USE_TLS:
                server.starttls()
            if settings.MAIL_USERNAME and settings.MAIL_PASSWORD:
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        log.error(f"Failed to send email to {to_email}: {exc}")
        return False


async def send_otp_email(to_email: str, otp: str, purpose: str = "Password Reset") -> bool:
    """Send one-time verification password email."""
    subject = f"Your Tempest Progress Tracker {purpose} Code"
    body = (
        f"Hello,\n\n"
        f"Your verification code for {purpose} is: {otp}\n\n"
        f"This code will expire in 10 minutes. If you did not request this, please ignore this email.\n\n"
        f"— Tempest Progress Tracker Team"
    )
    return await send_email(to_email=to_email, subject=subject, body_text=body)

