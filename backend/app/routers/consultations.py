from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, request_meta
from app.db import get_db
from app.models import ROLE_PROFESSIONAL, CaseAccessGrant, ConsultationNote, ConsultationRequest, User
from app.schemas import ConsultationAction, ConsultationIn, NoteIn
from app.serializers import consultation_out, user_brief
from app.services.audit import audit
from app.services.notify import notify
from app.services.permissions import get_case_for, is_verified_professional

router = APIRouter(prefix="/api/consultations", tags=["consultations"])


def _get(db: Session, user: User, cid: int) -> ConsultationRequest:
    c = db.get(ConsultationRequest, cid)
    if not c:
        raise HTTPException(404, "Consultation not found")
    if c.user_id == user.id or (c.professional_id == user.id):
        return c
    if c.professional_id is None and c.status == "requested" and is_verified_professional(user):
        return c  # open request visible to verified professionals
    raise HTTPException(404, "Consultation not found")


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@router.post("", status_code=201)
def request_consultation(body: ConsultationIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.case_id:
        get_case_for(db, user, body.case_id, write=True)
    pro = None
    if body.professional_id:
        pro = db.get(User, body.professional_id)
        if not pro or not is_verified_professional(pro):
            raise HTTPException(422, "Please choose a verified legal professional")
    c = ConsultationRequest(user_id=user.id, case_id=body.case_id, professional_id=pro.id if pro else None, topic=body.topic,
                            message=body.message, preferred_mode=body.preferred_mode)
    db.add(c)
    if pro and body.case_id and body.share_case:
        if not db.scalar(select(CaseAccessGrant).where(CaseAccessGrant.case_id == body.case_id, CaseAccessGrant.grantee_id == pro.id, CaseAccessGrant.revoked_at.is_(None))):
            db.add(CaseAccessGrant(case_id=body.case_id, grantee_id=pro.id, granted_by=user.id, include_documents=body.share_documents))
            audit(db, user.id, "case.share", "case", body.case_id, sensitive=True, meta=request_meta(request), details={"grantee": pro.id, "via": "consultation"})
    db.flush()
    if pro:
        notify(db, pro, "consultation", "New consultation request", f"{user.full_name}: {body.topic}", "/app/professional")
    notify(db, user, "consultation", "Consultation request sent", f"Your request “{body.topic}” was sent.", "/app/consultations", email=False)
    audit(db, user.id, "consultation.request", "consultation", c.id, meta=request_meta(request))
    db.commit()
    return consultation_out(c)


@router.get("")
def list_consultations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role_name == ROLE_PROFESSIONAL:
        stmt = select(ConsultationRequest).where(ConsultationRequest.professional_id == user.id)
        if is_verified_professional(user):
            stmt = select(ConsultationRequest).where(or_(ConsultationRequest.professional_id == user.id,
                                                         (ConsultationRequest.professional_id.is_(None)) & (ConsultationRequest.status == "requested")))
    else:
        stmt = select(ConsultationRequest).where(ConsultationRequest.user_id == user.id)
    return [consultation_out(c) for c in db.scalars(stmt.order_by(ConsultationRequest.created_at.desc()))]


@router.get("/upcoming")
def upcoming(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    stmt = select(ConsultationRequest).where(
        ConsultationRequest.status == "scheduled", ConsultationRequest.scheduled_at >= now - timedelta(hours=1),
        or_(ConsultationRequest.user_id == user.id, ConsultationRequest.professional_id == user.id),
    ).order_by(ConsultationRequest.scheduled_at)
    return [consultation_out(c) for c in db.scalars(stmt)]


@router.post("/{cid}/action")
def act(cid: int, body: ConsultationAction, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _get(db, user, cid)
    is_client = c.user_id == user.id
    if body.action == "cancel":
        if not is_client or c.status in ("completed", "cancelled", "declined"):
            raise HTTPException(409, "This consultation cannot be cancelled")
        c.status = "cancelled"
        if c.professional_id:
            notify(db, c.professional_id, "consultation", "Consultation cancelled", c.topic, "/app/professional")
    else:
        if is_client or not is_verified_professional(user):
            raise HTTPException(403, "Only the verified legal professional can do this")
        if body.action == "accept":
            if c.status != "requested":
                raise HTTPException(409, "Only new requests can be accepted")
            c.professional_id, c.status = user.id, "accepted"
        elif body.action == "decline":
            if c.status not in ("requested", "accepted"):
                raise HTTPException(409, "Cannot decline at this stage")
            c.status = "declined"
        elif body.action == "schedule":
            if c.status not in ("accepted", "scheduled") or c.professional_id != user.id:
                raise HTTPException(409, "Accept the request before scheduling")
            if not body.scheduled_at or _utc(body.scheduled_at) < datetime.now(timezone.utc):
                raise HTTPException(422, "Choose a future date and time")
            c.scheduled_at, c.status, c.reminder_sent_at = _utc(body.scheduled_at), "scheduled", None
        elif body.action == "complete":
            if c.status != "scheduled" or c.professional_id != user.id:
                raise HTTPException(409, "Only scheduled consultations can be completed")
            c.status = "completed"
        when = f" on {c.scheduled_at:%d %b %Y %H:%M} UTC" if c.scheduled_at and body.action == "schedule" else ""
        notify(db, c.user_id, "consultation", f"Consultation {c.status}", f"“{c.topic}” was {c.status} by {user.full_name}{when}." + (f"\n{body.note}" if body.note else ""), "/app/consultations")
    audit(db, user.id, f"consultation.{body.action}", "consultation", c.id, meta=request_meta(request))
    db.commit()
    return consultation_out(c)


@router.get("/{cid}/notes")
def list_notes(cid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _get(db, user, cid)
    notes = c.notes if c.professional_id == user.id else [n for n in c.notes if n.shared_with_client]
    return [{"id": n.id, "content": n.content, "shared_with_client": n.shared_with_client, "created_at": n.created_at.isoformat(),
             "author": user_brief(db.get(User, n.author_id))} for n in notes]


@router.post("/{cid}/notes", status_code=201)
def add_note(cid: int, body: NoteIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _get(db, user, cid)
    if c.professional_id != user.id:
        raise HTTPException(403, "Only the assigned professional can add consultation notes")
    n = ConsultationNote(consultation_id=c.id, author_id=user.id, content=body.content, shared_with_client=body.shared_with_client)
    db.add(n)
    if body.shared_with_client:
        notify(db, c.user_id, "consultation", "New note from your lawyer", c.topic, "/app/consultations")
    audit(db, user.id, "consultation.note", "consultation", c.id, meta=request_meta(request))
    db.commit()
    return {"id": n.id, "content": n.content, "shared_with_client": n.shared_with_client, "created_at": n.created_at.isoformat()}


def send_due_reminders(db: Session) -> int:
    """Send a reminder ~24h before each scheduled consultation (idempotent)."""
    now = datetime.now(timezone.utc)
    due = db.scalars(select(ConsultationRequest).where(
        ConsultationRequest.status == "scheduled", ConsultationRequest.reminder_sent_at.is_(None),
        ConsultationRequest.scheduled_at <= now + timedelta(hours=24), ConsultationRequest.scheduled_at >= now)).all()
    for c in due:
        msg = f"Reminder: “{c.topic}” is scheduled for {_utc(c.scheduled_at):%d %b %Y %H:%M} UTC."
        notify(db, c.user_id, "consultation_reminder", "Upcoming consultation", msg + " Take your briefing document.", "/app/consultations")
        if c.professional_id:
            notify(db, c.professional_id, "consultation_reminder", "Upcoming consultation", msg, "/app/professional")
        c.reminder_sent_at = now
    db.commit()
    return len(due)
