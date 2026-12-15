from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.db import get_db
from app.models import (
    ROLE_PROFESSIONAL,
    AIConversation,
    AuditLog,
    CaseAccessGrant,
    CaseRecord,
    Complaint,
    ConsultationRequest,
    Document,
    User,
)
from app.serializers import case_out, complaint_out, consultation_out, user_brief
from app.services.permissions import is_verified_professional

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
ACTIVE = {"submitted", "under_review", "additional_info_required", "referred"}


@router.get("/citizen")
def citizen_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    complaints = db.scalars(select(Complaint).where(Complaint.user_id == user.id)).all()
    docs = db.scalars(select(Document).where(Document.owner_id == user.id, Document.deleted_at.is_(None))).all()
    cases = db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id).order_by(CaseRecord.updated_at.desc())).all()
    convs = db.scalars(select(AIConversation).where(AIConversation.user_id == user.id).order_by(AIConversation.updated_at.desc()).limit(5)).all()
    now = datetime.now(timezone.utc)
    upcoming = db.scalars(select(ConsultationRequest).where(ConsultationRequest.user_id == user.id, ConsultationRequest.status == "scheduled",
                                                            ConsultationRequest.scheduled_at >= now).order_by(ConsultationRequest.scheduled_at).limit(5)).all()
    activity = db.scalars(select(AuditLog).where(AuditLog.actor_id == user.id, ~AuditLog.action.like("auth.%")).order_by(AuditLog.created_at.desc()).limit(8)).all()

    by_status: dict[str, int] = {}
    by_cat: dict[str, int] = {}
    for c in complaints:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        k = c.category.name_en if c.category else "Uncategorised"
        by_cat[k] = by_cat.get(k, 0) + 1
    months = []
    for i in range(5, -1, -1):
        y, m = now.year, now.month - i
        while m <= 0:
            m += 12
            y -= 1
        months.append((datetime(y, m, 1).strftime("%b %Y"), y, m))
    monthly = []
    for label, y, m in months:
        def _in(ts):
            return ts is not None and ts.year == y and ts.month == m
        monthly.append({"month": label, "complaints": sum(1 for c in complaints if _in(c.created_at)), "documents": sum(1 for d in docs if _in(d.uploaded_at))})

    return {
        "totals": {
            "complaints": sum(1 for c in complaints if c.status != "draft"),
            "drafts": by_status.get("draft", 0),
            "active": sum(by_status.get(s, 0) for s in ACTIVE),
            "resolved": by_status.get("resolved", 0) + by_status.get("closed", 0),
            "pending_review": by_status.get("submitted", 0) + by_status.get("under_review", 0),
            "info_required": by_status.get("additional_info_required", 0),
            "documents": len(docs),
            "cases": len(cases),
        },
        "complaints_by_status": [{"status": k, "count": v} for k, v in by_status.items()],
        "complaints_by_category": [{"category": k, "count": v} for k, v in by_cat.items()],
        "monthly_activity": monthly,
        "recent_complaints": [complaint_out(c, full=False) for c in sorted(complaints, key=lambda c: c.updated_at or c.created_at, reverse=True)[:5]],
        "recent_cases": [case_out(c, full=False) for c in cases[:4]],
        "upcoming_consultations": [consultation_out(c) for c in upcoming],
        "recent_conversations": [{"id": c.id, "title": c.title, "topic": c.topic, "updated_at": c.updated_at.isoformat()} for c in convs],
        "recent_activity": [{"action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "created_at": a.created_at.isoformat()} for a in activity],
    }


@router.get("/professional")
def professional_dashboard(user: User = Depends(require_roles(ROLE_PROFESSIONAL)), db: Session = Depends(get_db)):
    grants = db.scalars(select(CaseAccessGrant).where(CaseAccessGrant.grantee_id == user.id, CaseAccessGrant.revoked_at.is_(None))).all()
    cons = db.scalars(select(ConsultationRequest).where(ConsultationRequest.professional_id == user.id)).all()
    open_reqs = db.scalars(select(ConsultationRequest).where(ConsultationRequest.professional_id.is_(None), ConsultationRequest.status == "requested")).all() \
        if is_verified_professional(user) else []
    by_status: dict[str, int] = {}
    for c in cons:
        by_status[c.status] = by_status.get(c.status, 0) + 1
    return {
        "verification_status": user.profile.professional_status if user.profile else "none",
        "shared_cases": [case_out(g.case, full=False) | {"owner": user_brief(g.case.user), "include_documents": g.include_documents,
                                                         "shared_at": g.created_at.isoformat()} for g in grants],
        "consultations_by_status": [{"status": k, "count": v} for k, v in by_status.items()],
        "open_requests": len(open_reqs),
        "upcoming": [consultation_out(c) for c in sorted((c for c in cons if c.status == "scheduled" and c.scheduled_at), key=lambda c: c.scheduled_at)][:6],
        "totals": {"assigned": len(cons), "shared_cases": len(grants), "completed": by_status.get("completed", 0),
                   "pending": by_status.get("requested", 0) + by_status.get("accepted", 0)},
    }
