"""
app/services/email.py
─────────────────────
Multi-provider email delivery abstraction supporting:
1. Resend (Primary transactional API)
2. Brevo (Optional secondary transactional API)
3. SMTP / Gmail SMTP (Standard email protocol)
4. In-memory Mailbox sink for tests & offline development

Provides professional HTML and plain-text email templates with
Tempest Progress Tracker branding, 6-digit code, expiry, and security warnings.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings

log = logging.getLogger("tempest.email")

# In-memory mailbox for tests and local development inspection
outbox: List[Dict[str, Any]] = []

# Persistent HTTP client pool for low-latency delivery
_http_client: Optional[httpx.AsyncClient] = None
# Circuit-breaker: disable Resend if domain is unverified / returns 403
_resend_unverified_domain: bool = False


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=httpx.Timeout(6.0, connect=3.0))
    return _http_client


def clear_outbox() -> None:
    """Clear captured emails in outbox."""
    outbox.clear()


def build_email_template(
    to_email: str,
    otp: str,
    purpose: str,
    expiry_minutes: int = 10,
) -> tuple[str, str, str]:
    """
    Returns (subject, body_text, body_html) for account verification, password reset, or resend.
    """
    if purpose == "account_verification":
        subject = "Verify your Tempest Progress Tracker account"
        heading = "Confirm your email address"
        intro = (
            "Thank you for registering with Tempest Progress Tracker. "
            "Please enter this 6-digit verification code to activate your account:"
        )
    elif purpose == "password_reset":
        subject = "Reset your Tempest Progress Tracker password"
        heading = "Password reset request"
        intro = (
            "We received a request to reset your Tempest Progress Tracker password. "
            "Use this 6-digit code to complete the verification step:"
        )
    else:
        subject = "Your Tempest Progress Tracker verification code"
        heading = "New verification code"
        intro = (
            f"Here is your requested verification code for {purpose}:"
        )

    body_text = (
        f"Tempest Progress Tracker\n"
        f"────────────────────────────────────────\n\n"
        f"Hello,\n\n"
        f"{intro}\n\n"
        f"    Verification Code: {otp}\n\n"
        f"• This code expires in {expiry_minutes} minutes.\n"
        f"• Do not share this code with anyone. Our team will never ask for your code.\n"
        f"• If you did not make this request, you can safely ignore this email.\n\n"
        f"— Tempest Progress Tracker Team\n"
    )

    body_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{subject}</title>
  <style>
    body {{
      margin: 0;
      padding: 0;
      background-color: #0F172A;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      color: #334155;
    }}
    .wrapper {{
      width: 100%;
      table-layout: fixed;
      background-color: #0F172A;
      padding: 40px 16px;
    }}
    .card {{
      max-width: 540px;
      margin: 0 auto;
      background-color: #FFFAF2;
      border-radius: 12px;
      overflow: hidden;
      border: 1px solid #E2D8C8;
      box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
    }}
    .header {{
      background-color: #1E6091;
      padding: 32px 24px;
      text-align: center;
    }}
    .header h1 {{
      margin: 0;
      color: #FFFAF2;
      font-size: 22px;
      letter-spacing: 0.5px;
      font-weight: 700;
    }}
    .header p {{
      margin: 6px 0 0;
      color: #BFE9FF;
      font-size: 13px;
      letter-spacing: 1px;
      text-transform: uppercase;
    }}
    .content {{
      padding: 36px 32px;
      line-height: 1.6;
    }}
    .content h2 {{
      margin-top: 0;
      font-size: 20px;
      color: #0F172A;
    }}
    .content p {{
      color: #475569;
      font-size: 15px;
      margin: 12px 0;
    }}
    .code-box {{
      margin: 28px 0;
      padding: 20px;
      background-color: #F4E3C1;
      border: 2px dashed #1E6091;
      border-radius: 10px;
      text-align: center;
    }}
    .code {{
      font-size: 34px;
      font-weight: 800;
      letter-spacing: 10px;
      color: #0F172A;
      font-family: 'Courier New', Courier, monospace;
      margin: 0;
    }}
    .meta {{
      font-size: 13px;
      color: #64748B;
      margin-top: 8px;
    }}
    .security-notice {{
      background-color: #F1F5F9;
      border-left: 4px solid #1E6091;
      padding: 12px 16px;
      margin-top: 24px;
      border-radius: 4px;
      font-size: 13px;
      color: #475569;
    }}
    .footer {{
      padding: 24px 32px;
      background-color: #F8FAFC;
      border-top: 1px solid #E2E8F0;
      text-align: center;
      font-size: 12px;
      color: #94A3B8;
    }}
  </style>
</head>
<body>
  <div class="wrapper">
    <div class="card">
      <div class="header">
        <p>Tempest Progress Tracker</p>
        <h1>{heading}</h1>
      </div>
      <div class="content">
        <p>Hello,</p>
        <p>{intro}</p>
        <div class="code-box">
          <p class="code">{otp}</p>
          <div class="meta">Valid for {expiry_minutes} minutes</div>
        </div>
        <div class="security-notice">
          <strong>Security Notice:</strong> Never share this code with anyone. Tempest staff will never ask for your verification code. If you did not request this code, no action is needed and your account remains secure.
        </div>
      </div>
      <div class="footer">
        &copy; Tempest Progress Tracker &bull; Student Attendance &amp; Productivity System
      </div>
    </div>
  </div>
</body>
</html>
"""
    return subject, body_text, body_html


async def _send_via_resend(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str],
) -> bool:
    """Deliver email via Resend transactional HTTPS API."""
    global _resend_unverified_domain
    if _resend_unverified_domain:
        return False

    if not settings.RESEND_API_KEY:
        log.warning("Resend selected but RESEND_API_KEY is not set.")
        return False

    url = "https://api.resend.com/emails"
    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY}",
        "Content-Type": "application/json",
    }
    payload: Dict[str, Any] = {
        "from": settings.RESEND_FROM_EMAIL or "onboarding@resend.dev",
        "to": [to_email],
        "subject": subject,
        "text": body_text,
    }
    if body_html:
        payload["html"] = body_html

    try:
        client = _get_http_client()
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code in (200, 201):
            log.info(f"Email sent via Resend to {to_email}")
            return True
        log.error(f"Resend API error status={resp.status_code}: {resp.text}")
        if resp.status_code == 403 and ("only send testing emails" in resp.text or "verify a domain" in resp.text):
            log.warning("Resend unverified domain detected; enabling circuit breaker to skip Resend.")
            _resend_unverified_domain = True
        return False
    except Exception as exc:
        log.error(f"Resend connection error: {exc}")
        return False


async def _send_via_brevo(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str],
) -> bool:
    """Deliver email via Brevo transactional HTTPS API."""
    if not settings.BREVO_API_KEY:
        log.warning("Brevo selected but BREVO_API_KEY is not set.")
        return False

    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "api-key": settings.BREVO_API_KEY,
        "Content-Type": "application/json",
    }
    import email.utils
    raw_from = settings.BREVO_FROM_EMAIL or settings.MAIL_FROM or "noreply@tempest.app"
    sender_name, sender_email = email.utils.parseaddr(raw_from)
    if not sender_email:
        sender_email = raw_from
    if not sender_name:
        sender_name = "Tempest Progress Tracker"

    payload: Dict[str, Any] = {
        "sender": {"email": sender_email, "name": sender_name},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body_text,
    }
    if body_html:
        payload["htmlContent"] = body_html

    try:
        client = _get_http_client()
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code in (200, 201):
            log.info(f"Email sent via Brevo to {to_email}")
            return True
        log.error(f"Brevo API error status={resp.status_code}: {resp.text}")
        return False
    except Exception as exc:
        log.error(f"Brevo connection error: {exc}")
        return False


def _send_via_smtp_sync(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str],
) -> bool:
    """Deliver email via standard SMTP (e.g. Gmail App Password)."""
    if not settings.MAIL_HOST:
        log.warning("SMTP selected but MAIL_HOST is not set.")
        return False

    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.MAIL_FROM or settings.MAIL_USERNAME or "noreply@tempest.app"
        msg["To"] = to_email

        msg.attach(MIMEText(body_text, "plain"))
        if body_html:
            msg.attach(MIMEText(body_html, "html"))

        with smtplib.SMTP(settings.MAIL_HOST, settings.MAIL_PORT, timeout=8) as server:
            if settings.MAIL_USE_TLS:
                server.starttls()
            if settings.MAIL_USERNAME and settings.MAIL_PASSWORD:
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
            server.send_message(msg)
        log.info(f"Email sent via SMTP to {to_email}")
        return True
    except Exception as exc:
        log.error(f"Failed to send email via SMTP to {to_email}: {exc}")
        return False


async def send_email(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
) -> bool:
    """
    Send email via configured provider with fallback support.
    In development or test mode without provider keys, routes to in-memory sink.
    """
    record = {
        "to": to_email,
        "subject": subject,
        "body_text": body_text,
        "body_html": body_html,
    }
    outbox.append(record)

    # In test mode, always use in-memory sink
    if settings.is_testing:
        log.info(f"[TEST MAIL SINK] To: {to_email} | Subject: {subject}")
        return True

    # If in development and no provider key configured, use local sink
    has_resend = bool(settings.RESEND_API_KEY) and not _resend_unverified_domain
    has_brevo = bool(settings.BREVO_API_KEY)
    has_smtp = bool(settings.MAIL_HOST and settings.MAIL_USERNAME)

    if settings.APP_ENV == "development" and not (has_resend or has_brevo or has_smtp):
        log.info(f"[DEV MAIL SINK] To: {to_email} | Subject: {subject}")
        return True

    # Smart provider selection:
    # Brevo delivers to ALL recipient addresses without sandbox domain verification hurdles.
    # If Brevo is configured, prioritize Brevo unless user explicitly set EMAIL_PROVIDER=resend.
    configured_provider = (settings.EMAIL_PROVIDER or "").lower().strip()
    if configured_provider == "resend" and has_resend:
        providers_order = ["resend", "brevo", "smtp"]
    elif configured_provider == "smtp" and has_smtp:
        providers_order = ["smtp", "brevo", "resend"]
    elif has_brevo:
        providers_order = ["brevo", "resend", "smtp"]
    elif has_resend:
        providers_order = ["resend", "brevo", "smtp"]
    elif has_smtp:
        providers_order = ["smtp"]
    else:
        providers_order = []

    success = False
    for p in providers_order:
        if p == "resend" and has_resend:
            success = await _send_via_resend(to_email, subject, body_text, body_html)
        elif p == "brevo" and has_brevo:
            success = await _send_via_brevo(to_email, subject, body_text, body_html)
        elif p == "smtp" and has_smtp:
            import asyncio
            loop = asyncio.get_running_loop()
            success = await loop.run_in_executor(
                None, _send_via_smtp_sync, to_email, subject, body_text, body_html
            )
        if success:
            break

    return success


async def send_otp_email(
    to_email: str,
    otp: str,
    purpose: str = "password_reset",
) -> bool:
    """Send one-time verification code email with professional template."""
    subject, body_text, body_html = build_email_template(
        to_email=to_email,
        otp=otp,
        purpose=purpose,
        expiry_minutes=settings.OTP_EXPIRY_MINUTES,
    )
    return await send_email(
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
    )
