from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import request_meta, require_roles
from app.db import get_db
from app.models import ROLE_OFFICER, Complaint, ComplaintAssignment, ComplaintCategory, User
from app.schemas import StatusChangeIn
from app.serializers import complaint_out
from app.services.audit import audit
from app.services.complaints import STAFF_TRANSITIONS, staff_change_status
from app.services.permissions import get_complaint_for

router = APIRouter(prefix="/api/officer", tags=["officer"])
officer_only = require_roles(ROLE_OFFICER)


@router.get("/complaints")
def assigned(status_: str | None = None, category: str | None = None, user: User = Depends(officer_only), db: Session = Depends(get_db)):
    stmt = (select(Complaint).join(ComplaintAssignment, ComplaintAssignment.complaint_id == Complaint.id)
            .where(ComplaintAssignment.officer_id == user.id, ComplaintAssignment.active.is_(True)))
    if status_:
        stmt = stmt.where(Complaint.status == status_)
    if category:
        stmt = stmt.join(ComplaintCategory, Complaint.category_id == ComplaintCategory.id).where(ComplaintCategory.slug == category)
    rows = db.scalars(stmt.order_by(Complaint.submitted_at.desc())).all()
    out = []
    for c in rows:
        d = complaint_out(c, full=False)
        d["allowed_transitions"] = sorted(STAFF_TRANSITIONS.get(c.status, set()))
        out.append(d)
    return out


@router.get("/stats")
def stats(user: User = Depends(officer_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Complaint).join(ComplaintAssignment, ComplaintAssignment.complaint_id == Complaint.id)
                      .where(ComplaintAssignment.officer_id == user.id, ComplaintAssignment.active.is_(True))).all()
    by_status: dict[str, int] = {}
    by_cat: dict[str, int] = {}
    for c in rows:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        k = c.category.slug if c.category else "other"
        by_cat[k] = by_cat.get(k, 0) + 1
    return {"total": len(rows), "by_status": by_status, "by_category": by_cat,
            "awaiting_action": sum(by_status.get(s, 0) for s in ("submitted", "under_review"))}


@router.post("/complaints/{complaint_id}/status")
def change_status(complaint_id: int, body: StatusChangeIn, request: Request, user: User = Depends(officer_only), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id)  # 404 unless actively assigned
    frm = c.status
    staff_change_status(db, c, body.status, user, body.note)
    audit(db, user.id, "complaint.status_change", "complaint", c.id, meta=request_meta(request), details={"from": frm, "to": body.status})
    db.commit()
    d = complaint_out(c, include_history=True)
    d["allowed_transitions"] = sorted(STAFF_TRANSITIONS.get(c.status, set()))
    return d
