"""In-app notifications with optional SMTP email delivery."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Notification, NotificationPreference, User

log = logging.getLogger("justice_ai.notify")
settings = get_settings()


def send_email(to: str, subject: str, body: str) -> bool:
    """Send via SMTP when configured. Returns False (and logs) when not configured."""
    if not settings.smtp_enabled:
        log.info("SMTP not configured – email to %s not sent: %s", to, subject)
        return False
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = f"[JUSTICE AI] {subject}"
    msg.set_content(body + "\n\n—\nJUSTICE AI provides general legal information, not legal advice.")
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            if settings.SMTP_TLS:
                s.starttls()
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            s.send_message(msg)
        return True
    except Exception as exc:  # pragma: no cover - network
        log.warning("SMTP send failed: %s", exc)
        return False


# Notification type -> preference category. Types not listed (security, account,
# admin, privacy, assignment, case_shared, document_uploaded) are never gated:
# they are account-safety or work-assignment messages.
_PREF_CATEGORY = {
    "complaint_status": "complaint_updates",
    "complaint_submitted": "complaint_updates",
    "complaint_document": "complaint_updates",
    "consultation": "consultation_reminders",
    "consultation_reminder": "consultation_reminders",
    "pending_task": "pending_tasks",
}


def _preference_allows(db: Session, user_id: int, type_: str) -> bool:
    category = _PREF_CATEGORY.get(type_)
    if category is None:
        return True
    pref = db.get(NotificationPreference, user_id)
    return True if pref is None else bool(getattr(pref, category))


def notify(
    db: Session,
    user: User | int,
    type_: str,
    title: str,
    body: str = "",
    link: str | None = None,
    *,
    email: bool = True,
) -> Notification:
    if isinstance(user, int):
        user = db.get(User, user)
    if not _preference_allows(db, user.id, type_):
        # User opted out of this category: do not create (or email) it.
        # Return an unsaved placeholder so callers need no special casing.
        return Notification(user_id=user.id, type=type_, title=title, body=body, link=link)
    n = Notification(user_id=user.id, type=type_, title=title, body=body, link=link)
    wants_email = email and (user.profile is None or user.profile.notify_email)
    if wants_email:
        link_txt = f"\n\nOpen: {settings.FRONTEND_URL}{link}" if link else ""
        n.emailed = send_email(user.email, title, body + link_txt)
    db.add(n)
    return n


def notify_admins(db: Session, title: str, body: str, link: str | None = None) -> None:
    from sqlalchemy import select

    from app.models import Role

    for admin in db.scalars(select(User).join(Role).where(Role.name == "administrator", User.is_active.is_(True))):
        notify(db, admin, "admin", title, body, link, email=False)
