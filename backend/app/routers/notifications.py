from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db import get_db
from app.models import Notification, User
from app.serializers import notification_out

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(unread_only: bool = False, limit: int = 50, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).limit(min(max(limit, 1), 200))).all()
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)))
    return {"unread": unread, "items": [notification_out(n) for n in rows]}


@router.post("/{nid}/read")
def mark_read(nid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    n.read_at = n.read_at or datetime.now(timezone.utc)
    db.commit()
    return notification_out(n)


@router.post("/read-all")
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=datetime.now(timezone.utc)))
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- Smart Notification Center (upgrade)
from datetime import timedelta  # noqa: E402

from app.models import CaseRecord, Complaint, ConsultationRequest, NotificationPreference  # noqa: E402
from app.schemas import NotificationPrefsIn  # noqa: E402
from app.serializers import notification_prefs_out  # noqa: E402


@router.get("/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return notification_prefs_out(db.get(NotificationPreference, user.id))


@router.put("/preferences")
def put_preferences(body: NotificationPrefsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.get(NotificationPreference, user.id)
    if pref is None:
        pref = NotificationPreference(user_id=user.id)
        db.add(pref)
    for field in ("complaint_updates", "consultation_reminders", "pending_tasks"):
        value = getattr(body, field)
        if value is not None:
            setattr(pref, field, value)
    db.commit()
    db.refresh(pref)
    return notification_prefs_out(pref)


@router.get("/pending-tasks")
def pending_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Real pending tasks derived from the user's own records (nothing invented)."""
    pref = db.get(NotificationPreference, user.id)
    if pref is not None and not pref.pending_tasks:
        return {"enabled": False, "items": []}
    items = []
    drafts = db.scalars(select(Complaint).where(Complaint.user_id == user.id, Complaint.status == "draft")
                        .order_by(Complaint.updated_at.desc())).all()
    for c in drafts:
        items.append({"kind": "draft_complaint", "title": f"Draft complaint not submitted: {c.title}",
                      "detail": f"Reference {c.reference_no}. Review and submit it when ready.",
                      "link": f"/app/complaints/{c.id}/edit", "created_at": (c.updated_at or c.created_at).isoformat()})
    info = db.scalars(select(Complaint).where(Complaint.user_id == user.id,
                                              Complaint.status == "additional_info_required")).all()
    for c in info:
        items.append({"kind": "info_required", "title": f"More information requested: {c.reference_no}",
                      "detail": c.title, "link": f"/app/complaints/{c.id}",
                      "created_at": (c.updated_at or c.created_at).isoformat()})
    cases = db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id, CaseRecord.status == "active")).all()
    for case in cases:
        missing = case.missing_information or []
        if missing:
            items.append({"kind": "case_missing_info", "title": f"Case needs information: {case.title}",
                          "detail": f"{len(missing)} item(s) still to confirm, e.g. {missing[0]}",
                          "link": f"/app/cases/{case.id}", "created_at": (case.updated_at or case.created_at).isoformat()})
    now = datetime.now(timezone.utc)
    upcoming = db.scalars(select(ConsultationRequest).where(
        ConsultationRequest.user_id == user.id, ConsultationRequest.status == "scheduled",
        ConsultationRequest.scheduled_at.is_not(None),
        ConsultationRequest.scheduled_at >= now - timedelta(days=1),
        ConsultationRequest.scheduled_at <= now + timedelta(days=7))).all()
    for c in upcoming:
        items.append({"kind": "consultation_upcoming", "title": f"Upcoming consultation: {c.topic}",
                      "detail": f"Scheduled for {c.scheduled_at.isoformat()}. Take your briefing document.",
                      "link": "/app/consultations", "created_at": c.created_at.isoformat()})
    return {"enabled": True, "items": items}
