from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, request_meta, require_verified_email
from app.db import get_db
from app.models import Complaint, ComplaintCategory, ComplaintStatusHistory, Document, OfficialPortal, User
from app.schemas import ComplaintIn, ComplaintUpdate, ResponseIn
from app.serializers import complaint_out, document_out, portal_out
from app.services.ai import get_engine, log_usage, portal_catalog
from app.services.audit import audit
from app.services.complaints import EDITABLE, STATUS_LABEL, WITHDRAWABLE, new_reference, set_status
from app.services.notify import notify, notify_admins
from app.services.pdf import build_pdf
from app.services.permissions import get_complaint_for

router = APIRouter(prefix="/api/complaints", tags=["complaints"])

NOT_FILED = ("Submitting here records your complaint inside JUSTICE AI for review and guidance. "
             "It is NOT automatically filed with any government department.")


def _category(db: Session, slug: str | None) -> ComplaintCategory | None:
    if not slug:
        return None
    cat = db.scalar(select(ComplaintCategory).where(ComplaintCategory.slug == slug))
    if not cat:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown complaint category '{slug}'")
    return cat


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"slug": c.slug, "name_en": c.name_en, "name_ur": c.name_ur} for c in db.scalars(select(ComplaintCategory).order_by(ComplaintCategory.id))]


@router.get("")
def list_mine(status_: str | None = None, category: str | None = None, q: str | None = None,
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Complaint).where(Complaint.user_id == user.id)
    if status_:
        stmt = stmt.where(Complaint.status == status_)
    if category:
        stmt = stmt.join(ComplaintCategory).where(ComplaintCategory.slug == category)
    if q:
        like = f"%{q[:100]}%"
        stmt = stmt.where(or_(Complaint.title.ilike(like), Complaint.reference_no.ilike(like)))
    return [complaint_out(c, full=False) for c in db.scalars(stmt.order_by(Complaint.created_at.desc()))]


@router.post("", status_code=201)
def create(body: ComplaintIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cat = _category(db, body.category)
    c = Complaint(reference_no=new_reference(db), user_id=user.id, category_id=cat.id if cat else None, title=body.title.strip(),
                  description=body.description, incident_date=body.incident_date, location=body.location,
                  involved_party=body.involved_party, preferred_language=body.preferred_language, status="draft",
                  consent_given=body.consent_given, consent_at=datetime.now(timezone.utc) if body.consent_given else None)
    db.add(c)
    db.flush()
    db.add(ComplaintStatusHistory(complaint_id=c.id, from_status=None, to_status="draft", changed_by=user.id, note="Draft created"))
    audit(db, user.id, "complaint.create_draft", "complaint", c.id, meta=request_meta(request))
    db.commit()
    db.refresh(c)
    return complaint_out(c, include_history=True)


@router.get("/{complaint_id}")
def detail(complaint_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id)
    if c.user_id != user.id:
        audit(db, user.id, "complaint.view_assigned", "complaint", c.id, sensitive=True, meta=request_meta(request), commit=True)
    out = complaint_out(c, include_history=True)
    out["documents"] = [document_out(d) for d in db.scalars(select(Document).where(Document.complaint_id == c.id, Document.deleted_at.is_(None)))]
    slugs = c.ai_suggested_portals or []
    out["portals"] = [portal_out(p) for p in db.scalars(select(OfficialPortal).where(OfficialPortal.slug.in_(slugs)))] if slugs else []
    out["notice"] = NOT_FILED
    return out


@router.patch("/{complaint_id}")
def update(complaint_id: int, body: ComplaintUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id, write=True)
    if c.status not in EDITABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Complaints in status '{STATUS_LABEL[c.status]}' cannot be edited")
    data = body.model_dump(exclude_unset=True)
    if "category" in data:
        cat = _category(db, data.pop("category"))
        c.category_id = cat.id if cat else None
    if data.get("consent_given") and not c.consent_given:
        c.consent_at = datetime.now(timezone.utc)
    for k, v in data.items():
        setattr(c, k, v)
    audit(db, user.id, "complaint.update", "complaint", c.id, meta=request_meta(request))
    db.commit()
    return complaint_out(c, include_history=True)


@router.delete("/{complaint_id}", status_code=204)
def delete_draft(complaint_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id, write=True)
    if c.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only drafts can be deleted. Submitted complaints can be withdrawn.")
    for d in db.scalars(select(Document).where(Document.complaint_id == c.id)):
        d.complaint_id = None
    db.delete(c)
    audit(db, user.id, "complaint.delete_draft", "complaint", complaint_id, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)


@router.post("/{complaint_id}/submit")
def submit(complaint_id: int, request: Request, user: User = Depends(require_verified_email), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id, write=True)
    if c.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only drafts can be submitted")
    if not c.consent_given:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please confirm the consent and privacy statement before submitting")
    if len((c.description or "").strip()) < 30:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please describe the incident in at least 30 characters")

    res = get_engine().complaint_analysis(
        title=c.title, description=c.description, category=c.category.slug if c.category else None,
        incident_date=c.incident_date.isoformat() if c.incident_date else None, location=c.location,
        party=c.involved_party, portals=portal_catalog(db), language=c.preferred_language,
    )
    log_usage(db, user.id, "complaint_analysis", res)
    a = res.output
    valid_slugs = {p["slug"] for p in portal_catalog(db)}
    c.ai_summary = a.summary
    c.ai_suggested_category = a.suggested_category
    c.ai_next_steps = list(dict.fromkeys(a.next_steps + [f"Missing detail to consider adding: {m}" for m in a.missing_details[:3]]))
    c.ai_suggested_portals = [s for s in a.suggested_portal_slugs if s in valid_slugs]  # never invent portals
    c.ai_mode = res.mode
    if not c.category_id:
        cat = db.scalar(select(ComplaintCategory).where(ComplaintCategory.slug == a.suggested_category)) or \
            db.scalar(select(ComplaintCategory).where(ComplaintCategory.slug == "other"))
        c.category = cat
    c.submitted_at = datetime.now(timezone.utc)
    set_status(db, c, "submitted", user, "Submitted by complainant", notify_owner=False)
    notify(db, user, "complaint_submitted", f"Complaint {c.reference_no} submitted",
           f"We received your complaint “{c.title}”. Reference: {c.reference_no}. {NOT_FILED}", f"/app/complaints/{c.id}")
    notify_admins(db, "New complaint awaiting assignment", f"{c.reference_no} ({c.category.slug if c.category else 'other'})", "/app/admin/complaints")
    audit(db, user.id, "complaint.submit", "complaint", c.id, meta=request_meta(request), details={"ai_mode": res.mode})
    db.commit()
    return detail(c.id, request, user, db)


@router.post("/{complaint_id}/withdraw")
def withdraw(complaint_id: int, body: ResponseIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id, write=True)
    if c.status not in WITHDRAWABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"A complaint that is '{STATUS_LABEL[c.status]}' cannot be withdrawn")
    set_status(db, c, "withdrawn", user, body.note, notify_owner=False)
    for a in c.assignments:
        if a.active:
            notify(db, a.officer_id, "complaint_status", f"{c.reference_no} withdrawn", "The complainant withdrew this complaint.", f"/app/officer/complaints/{c.id}", email=False)
    audit(db, user.id, "complaint.withdraw", "complaint", c.id, meta=request_meta(request))
    db.commit()
    return complaint_out(c, include_history=True)


@router.post("/{complaint_id}/respond")
def respond(complaint_id: int, body: ResponseIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Complainant provides the additional information requested by the officer."""
    c = get_complaint_for(db, user, complaint_id, write=True)
    if c.status != "additional_info_required":
        raise HTTPException(status.HTTP_409_CONFLICT, "No additional information has been requested")
    set_status(db, c, "under_review", user, f"Complainant response: {body.note}", notify_owner=False)
    for a in c.assignments:
        if a.active:
            notify(db, a.officer_id, "complaint_status", f"{c.reference_no}: information provided", body.note[:300], f"/app/officer/complaints/{c.id}")
    audit(db, user.id, "complaint.respond", "complaint", c.id, meta=request_meta(request))
    db.commit()
    return complaint_out(c, include_history=True)


@router.get("/{complaint_id}/summary.pdf")
def summary_pdf(complaint_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_complaint_for(db, user, complaint_id)
    docs = db.scalars(select(Document).where(Document.complaint_id == c.id, Document.deleted_at.is_(None))).all()
    portals = db.scalars(select(OfficialPortal).where(OfficialPortal.slug.in_(c.ai_suggested_portals or []))).all() if c.ai_suggested_portals else []
    sections = [
        {"heading": "Complaint details", "table": {"header": ["Field", "Value"], "widths": [120, 340], "rows": [
            ["Reference number", c.reference_no], ["Title", c.title], ["Category", c.category.name_en if c.category else "—"],
            ["Status", STATUS_LABEL[c.status]], ["Submitted", c.submitted_at.strftime("%d %b %Y %H:%M UTC") if c.submitted_at else "Not submitted"],
            ["Incident date", c.incident_date.isoformat() if c.incident_date else "—"], ["Location", c.location or "—"],
            ["Involved party", c.involved_party or "—"]]}},
        {"heading": "Description (as provided by the complainant)", "paragraphs": [c.description or "—"]},
        {"heading": f"AI-generated summary ({'live AI' if c.ai_mode == 'live' else 'demo mode'})", "paragraphs": [c.ai_summary or "Generated on submission."]},
        {"heading": "Recommended next steps", "bullets": c.ai_next_steps or []},
        {"heading": "Official complaint channels to consider", "bullets": [f"{p.name} — {p.complaint_url or p.website}" for p in portals]},
        {"heading": "Status history", "table": {"header": ["Date", "Status", "Note"], "widths": [90, 120, 250],
                                               "rows": [[h.created_at.strftime("%d %b %Y"), STATUS_LABEL.get(h.to_status, h.to_status), h.note or ""] for h in c.history]}},
        {"heading": "Attached documents", "bullets": [f"{d.original_filename} ({round(d.size_bytes / 1024)} KB, SHA-256 {d.sha256[:16]}…)" for d in docs]},
    ]
    pdf = build_pdf(f"Complaint summary – {c.reference_no}", f"Prepared for {c.user.full_name}. {NOT_FILED}", sections, footer_ref=c.reference_no)
    audit(db, user.id, "complaint.download_summary", "complaint", c.id, meta=request_meta(request), commit=True)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{c.reference_no}-summary.pdf"'})


@router.get("/stats/mine")
def my_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(Complaint.status, func.count()).where(Complaint.user_id == user.id).group_by(Complaint.status)).all()
    return {s: n for s, n in rows}
