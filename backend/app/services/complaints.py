from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Complaint, ComplaintStatusHistory, User
from app.services.notify import notify

# Staff (officer/admin) transitions. Citizens can only submit, respond and withdraw.
STAFF_TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"under_review"},
    "under_review": {"additional_info_required", "referred", "resolved"},
    "additional_info_required": {"under_review", "closed"},
    "referred": {"resolved", "closed"},
    "resolved": {"closed"},
}
WITHDRAWABLE = {"submitted", "under_review", "additional_info_required", "referred"}
EDITABLE = {"draft", "additional_info_required"}

STATUS_LABEL = {
    "draft": "Draft", "submitted": "Submitted", "under_review": "Under review",
    "additional_info_required": "Additional information required", "referred": "Referred",
    "resolved": "Resolved", "closed": "Closed", "withdrawn": "Withdrawn",
}


def new_reference(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        ref = f"JAI-{year}-" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not db.scalar(select(Complaint.id).where(Complaint.reference_no == ref)):
            return ref


def set_status(db: Session, c: Complaint, to: str, actor: User, note: str | None = None, *, notify_owner: bool = True) -> None:
    frm = c.status
    c.status = to
    db.add(ComplaintStatusHistory(complaint_id=c.id, from_status=frm, to_status=to, note=note, changed_by=actor.id))
    if notify_owner and actor.id != c.user_id:
        body = f"Your complaint {c.reference_no} is now: {STATUS_LABEL[to]}."
        if note:
            body += f"\n\nNote from reviewer: {note}"
        notify(db, c.user_id, "complaint_status", f"Complaint {c.reference_no} updated", body, f"/app/complaints/{c.id}")


def staff_change_status(db: Session, c: Complaint, to: str, actor: User, note: str | None) -> None:
    allowed = STAFF_TRANSITIONS.get(c.status, set())
    if to not in allowed:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Cannot move a complaint from '{c.status}' to '{to}'. Allowed: {', '.join(sorted(allowed)) or 'none'}")
    if to == "additional_info_required" and not note:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please describe what additional information is needed")
    set_status(db, c, to, actor, note)
