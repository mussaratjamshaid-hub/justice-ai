"""Administration. Admins manage the platform but do NOT get private complaint
narratives or documents by default: complaint lists are metadata-only, and
reading a complaint's full text needs a justified, audited 'sensitive access'
request. There is no admin endpoint that serves private documents."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import request_meta, require_admin
from app.core.security import hash_password
from app.db import get_db
from app.models import (
    ROLE_OFFICER,
    AIUsageLog,
    AuditLog,
    CaseRecord,
    Complaint,
    ComplaintAssignment,
    ComplaintCategory,
    ConsultationRequest,
    Document,
    LegalChunk,
    LegalSource,
    OfficialPortal,
    Role,
    User,
    UserProfile,
)
from app.routers.consultations import send_due_reminders
from app.schemas import (
    AssignIn,
    CreateStaffIn,
    LegalSourceIn,
    LegalSourceUpdate,
    PortalIn,
    ProfessionalDecisionIn,
    SensitiveAccessIn,
    StatusChangeIn,
    UserAdminUpdate,
)
from app.serializers import complaint_out, portal_out, user_brief, user_out
from app.services.ai import get_engine, index_source, reindex_all
from app.services.audit import audit
from app.services.complaints import STAFF_TRANSITIONS, staff_change_status
from app.services.notify import notify
from document_processor.extract import extract_text
from document_processor.validation import UploadRejected, validate_upload
from legal_knowledge_base.chunker import chunk_text

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ------------------------------------------------------------------ overview
@router.get("/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    users_by_role = dict(db.execute(select(Role.name, func.count(User.id)).join(User, User.role_id == Role.id).where(User.deleted_at.is_(None)).group_by(Role.name)).all())
    by_status = dict(db.execute(select(Complaint.status, func.count()).group_by(Complaint.status)).all())
    by_cat = dict(db.execute(select(ComplaintCategory.slug, func.count(Complaint.id)).join(Complaint, Complaint.category_id == ComplaintCategory.id).where(Complaint.status != "draft").group_by(ComplaintCategory.slug)).all())
    unassigned = db.scalar(select(func.count()).select_from(Complaint).where(
        Complaint.status.in_(("submitted", "under_review")),
        ~select(ComplaintAssignment.id).where(ComplaintAssignment.complaint_id == Complaint.id, ComplaintAssignment.active.is_(True)).exists()))
    # submissions per day (last 30 days)
    since = now - timedelta(days=29)
    subs = db.scalars(select(Complaint.submitted_at).where(Complaint.submitted_at.is_not(None), Complaint.submitted_at >= since)).all()
    days = {(since + timedelta(days=i)).date().isoformat(): 0 for i in range(30)}
    for s in subs:
        k = (s if s.tzinfo else s.replace(tzinfo=timezone.utc)).date().isoformat()
        if k in days:
            days[k] += 1
    pending_pros = db.scalar(select(func.count()).select_from(UserProfile).where(UserProfile.professional_status == "pending"))
    return {
        "users_total": sum(users_by_role.values()), "users_by_role": users_by_role,
        "complaints_total": sum(v for k, v in by_status.items() if k != "draft"), "complaints_by_status": by_status,
        "complaints_by_category": by_cat, "unassigned_complaints": unassigned,
        "pending_reviews": by_status.get("submitted", 0) + by_status.get("under_review", 0),
        "submissions_last_30_days": [{"date": k, "count": v} for k, v in days.items()],
        "cases_total": db.scalar(select(func.count()).select_from(CaseRecord)),
        "documents_total": db.scalar(select(func.count()).select_from(Document).where(Document.deleted_at.is_(None))),
        "consultations_total": db.scalar(select(func.count()).select_from(ConsultationRequest)),
        "pending_professional_verifications": pending_pros,
        "ai_mode": get_engine().mode,
    }


# ------------------------------------------------------------------ complaints (metadata only)
@router.get("/complaints")
def complaints(status_: str | None = None, category: str | None = None, unassigned: bool = False, q: str | None = None,
               admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(Complaint).where(Complaint.status != "draft")
    if status_:
        stmt = stmt.where(Complaint.status == status_)
    if category:
        stmt = stmt.join(ComplaintCategory, Complaint.category_id == ComplaintCategory.id).where(ComplaintCategory.slug == category)
    if q:
        stmt = stmt.where(or_(Complaint.reference_no.ilike(f"%{q[:50]}%"), Complaint.title.ilike(f"%{q[:50]}%")))
    out = []
    for c in db.scalars(stmt.order_by(Complaint.submitted_at.desc()).limit(500)):
        if unassigned and any(a.active for a in c.assignments):
            continue
        d = complaint_out(c, full=False)
        d["allowed_transitions"] = sorted(STAFF_TRANSITIONS.get(c.status, set()))
        out.append(d)
    return out


@router.post("/complaints/{complaint_id}/assign")
def assign(complaint_id: int, body: AssignIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(Complaint, complaint_id)
    if not c or c.status == "draft":
        raise HTTPException(404, "Complaint not found")
    officer = db.get(User, body.officer_id)
    if not officer or officer.role_name != ROLE_OFFICER or not officer.is_active:
        raise HTTPException(422, "Choose an active complaint officer")
    for a in c.assignments:
        a.active = False
    db.add(ComplaintAssignment(complaint_id=c.id, officer_id=officer.id, assigned_by=admin.id))
    notify(db, officer, "assignment", f"Complaint {c.reference_no} assigned to you", c.title, f"/app/officer/complaints/{c.id}")
    audit(db, admin.id, "complaint.assign", "complaint", c.id, meta=request_meta(request), details={"officer_id": officer.id})
    db.commit()
    db.refresh(c)
    return complaint_out(c, full=False)


@router.post("/complaints/{complaint_id}/status")
def admin_status(complaint_id: int, body: StatusChangeIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = db.get(Complaint, complaint_id)
    if not c or c.status == "draft":
        raise HTTPException(404, "Complaint not found")
    frm = c.status
    staff_change_status(db, c, body.status, admin, body.note)
    audit(db, admin.id, "complaint.status_change", "complaint", c.id, meta=request_meta(request), details={"from": frm, "to": body.status, "by": "admin"})
    db.commit()
    return complaint_out(c, full=False)


@router.post("/complaints/{complaint_id}/sensitive-access")
def sensitive_access(complaint_id: int, body: SensitiveAccessIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Break-glass read of a complaint's private narrative. Always audited and the complainant is informed."""
    c = db.get(Complaint, complaint_id)
    if not c:
        raise HTTPException(404, "Complaint not found")
    audit(db, admin.id, "complaint.sensitive_access", "complaint", c.id, sensitive=True, meta=request_meta(request), details={"reason": body.reason})
    notify(db, c.user_id, "privacy", "An administrator accessed your complaint",
           f"An administrator viewed the details of {c.reference_no}. Reason recorded: {body.reason}", f"/app/complaints/{c.id}")
    db.commit()
    return complaint_out(c, include_history=True)


# ------------------------------------------------------------------ users & officers
@router.get("/users")
def users(role: str | None = None, q: str | None = None, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(User).join(Role).where(User.deleted_at.is_(None))
    if role:
        stmt = stmt.where(Role.name == role)
    if q:
        stmt = stmt.where(or_(User.email.ilike(f"%{q[:80]}%"), User.full_name.ilike(f"%{q[:80]}%")))
    return [user_out(u) | {"last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}
            for u in db.scalars(stmt.order_by(User.created_at.desc()).limit(500))]


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserAdminUpdate, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or u.deleted_at:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and (body.is_active is False or (body.role and body.role != "administrator")):
        raise HTTPException(409, "You cannot deactivate or demote your own account")
    changes = {}
    if body.role:
        u.role_id = db.scalar(select(Role.id).where(Role.name == body.role))
        changes["role"] = body.role
        if body.role != ROLE_OFFICER:
            for a in db.scalars(select(ComplaintAssignment).where(ComplaintAssignment.officer_id == u.id, ComplaintAssignment.active.is_(True))):
                a.active = False
    if body.is_active is not None:
        u.is_active = body.is_active
        changes["is_active"] = body.is_active
    audit(db, admin.id, "admin.user_update", "user", u.id, sensitive=True, meta=request_meta(request), details=changes)
    db.commit()
    db.refresh(u)
    return user_out(u)


@router.post("/users", status_code=201)
def create_staff(body: CreateStaffIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already registered")
    u = User(email=body.email.lower(), full_name=body.full_name, password_hash=hash_password(body.temporary_password),
             role_id=db.scalar(select(Role.id).where(Role.name == body.role)), email_verified=True)
    u.profile = UserProfile()
    db.add(u)
    db.flush()
    audit(db, admin.id, "admin.create_staff", "user", u.id, sensitive=True, meta=request_meta(request), details={"role": body.role})
    db.commit()
    return user_out(u)


@router.get("/officers")
def officers(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    out = []
    for u in db.scalars(select(User).join(Role).where(Role.name == ROLE_OFFICER, User.deleted_at.is_(None))):
        active = db.scalars(select(Complaint).join(ComplaintAssignment, ComplaintAssignment.complaint_id == Complaint.id)
                            .where(ComplaintAssignment.officer_id == u.id, ComplaintAssignment.active.is_(True))).all()
        out.append({**user_brief(u), "email": u.email, "is_active": u.is_active,
                    "open_cases": sum(1 for c in active if c.status not in ("resolved", "closed", "withdrawn")),
                    "resolved_cases": sum(1 for c in active if c.status in ("resolved", "closed"))})
    return out


@router.get("/professionals")
def professionals(status_: str = "pending", admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).join(UserProfile, UserProfile.user_id == User.id).where(UserProfile.professional_status == status_, User.deleted_at.is_(None))).all()
    return [user_out(u) for u in rows]


@router.post("/professionals/{user_id}/decision")
def decide_professional(user_id: int, body: ProfessionalDecisionIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or not u.profile or u.role_name != "legal_professional":
        raise HTTPException(404, "Professional not found")
    if body.decision == "verified" and not (u.profile.bar_enrollment_no and u.profile.bar_council):
        raise HTTPException(422, "Bar council and enrolment number must be provided before verification")
    u.profile.professional_status = body.decision
    u.profile.professional_reviewed_by = admin.id
    u.profile.professional_reviewed_at = datetime.now(timezone.utc)
    notify(db, u, "account", f"Professional verification {body.decision}", body.note or "", "/app/profile")
    audit(db, admin.id, f"professional.{body.decision}", "user", u.id, sensitive=True, meta=request_meta(request), details={"note": body.note})
    db.commit()
    return user_out(u)


# ------------------------------------------------------------------ audit & AI usage
@router.get("/audit-logs")
def audit_logs(action: str | None = None, actor_id: int | None = None, sensitive: bool | None = None, page: int = 1, page_size: int = 50,
               admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action[:60]}%"))
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if sensitive is not None:
        stmt = stmt.where(AuditLog.sensitive.is_(sensitive))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    page_size = min(max(page_size, 1), 200)
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset((max(page, 1) - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "items": [
        {"id": r.id, "actor": user_brief(r.actor), "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id,
         "sensitive": r.sensitive, "ip": r.ip, "details": r.details, "created_at": r.created_at.isoformat()} for r in rows]}


@router.get("/ai-usage")
def ai_usage(days: int = 30, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=min(max(days, 1), 365))
    rows = db.scalars(select(AIUsageLog).where(AIUsageLog.created_at >= since)).all()
    by_feature: dict[str, dict] = {}
    by_day: dict[str, int] = {}
    for r in rows:
        f = by_feature.setdefault(r.feature, {"feature": r.feature, "calls": 0, "errors": 0, "avg_latency_ms": 0, "live": 0, "demo": 0})
        f["calls"] += 1
        f["errors"] += 0 if r.success else 1
        f["avg_latency_ms"] += r.latency_ms
        f["live" if r.mode == "live" else "demo"] += 1
        k = (r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc)).date().isoformat()
        by_day[k] = by_day.get(k, 0) + 1
    for f in by_feature.values():
        f["avg_latency_ms"] = round(f["avg_latency_ms"] / max(f["calls"], 1))
    recent_errors = [{"feature": r.feature, "error": r.error, "created_at": r.created_at.isoformat()} for r in sorted(rows, key=lambda r: r.created_at, reverse=True) if not r.success][:10]
    return {"mode": get_engine().mode, "total_calls": len(rows), "by_feature": list(by_feature.values()),
            "by_day": [{"date": k, "count": v} for k, v in sorted(by_day.items())], "recent_errors": recent_errors,
            "prompts": sorted({f"{r.prompt_name}@{r.prompt_version}" for r in rows if r.prompt_name})}


# ------------------------------------------------------------------ legal knowledge base
def _source_out(s: LegalSource) -> dict:
    return {"id": s.id, "slug": s.slug, "title": s.title, "jurisdiction": s.jurisdiction, "source_type": s.source_type, "year": s.year,
            "categories": s.categories, "official_url": s.official_url, "publisher": s.publisher,
            "publication_date": s.publication_date.isoformat() if s.publication_date else None,
            "verified_at": s.verified_at.isoformat() if s.verified_at else None, "verification_status": s.verification_status,
            "notes": s.notes, "is_active": s.is_active, "chunks": len(s.chunks),
            "official_text_chunks": sum(1 for c in s.chunks if c.is_official_text),
            "embedding_models": sorted({c.embedding_model for c in s.chunks if c.embedding_model})}


@router.get("/legal-sources")
def list_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_source_out(s) for s in db.scalars(select(LegalSource).order_by(LegalSource.title))]


def _ingest_text(db: Session, src: LegalSource, text: str) -> int:
    pieces = chunk_text(text)
    if not pieces:
        raise HTTPException(422, "No text could be chunked")
    for c in list(src.chunks):
        if c.is_official_text:
            db.delete(c)
    db.flush()
    start = max([c.chunk_index for c in src.chunks if not c.is_official_text] or [-1]) + 1
    for i, p in enumerate(pieces):
        src.chunks.append(LegalChunk(chunk_index=start + i, heading=p["heading"], content=p["content"], is_official_text=True))
    db.flush()
    return index_source(db, src)


@router.post("/legal-sources", status_code=201)
def create_source(body: LegalSourceIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(LegalSource).where(LegalSource.slug == body.slug)):
        raise HTTPException(409, "Slug already exists")
    data = body.model_dump(exclude={"text"})
    if data["verification_status"] == "verified_text" and not body.text:
        raise HTTPException(422, "verified_text requires the official text to be provided")
    src = LegalSource(**data, verified_at=datetime.now(timezone.utc).date() if data["verification_status"] != "unverified" else None)
    db.add(src)
    db.flush()
    n = _ingest_text(db, src, body.text) if body.text else 0
    audit(db, admin.id, "kb.source_create", "legal_source", src.id, meta=request_meta(request), details={"chunks": n})
    db.commit()
    return _source_out(src)


@router.patch("/legal-sources/{source_id}")
def update_source(source_id: int, body: LegalSourceUpdate, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    src = db.get(LegalSource, source_id)
    if not src:
        raise HTTPException(404, "Source not found")
    data = body.model_dump(exclude_unset=True)
    if data.get("verification_status") == "verified_text" and not any(c.is_official_text for c in src.chunks):
        raise HTTPException(422, "Upload the official text before marking this source verified_text")
    for k, v in data.items():
        setattr(src, k, v)
    if "verification_status" in data and data["verification_status"] != "unverified":
        src.verified_at = datetime.now(timezone.utc).date()
    audit(db, admin.id, "kb.source_update", "legal_source", src.id, meta=request_meta(request), details=data)
    db.commit()
    return _source_out(src)


@router.post("/legal-sources/{source_id}/upload")
async def upload_official_text(source_id: int, request: Request, file: UploadFile = File(...), publication_date: str | None = Form(None),
                               admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Upload the official PDF/DOCX/TXT of a law (e.g. downloaded from pakistancode.gov.pk)."""
    src = db.get(LegalSource, source_id)
    if not src:
        raise HTTPException(404, "Source not found")
    data = await file.read(25 * 1024 * 1024 + 1)
    try:
        vf = validate_upload(file.filename or "law.pdf", data, 25 * 1024 * 1024)
    except UploadRejected as exc:
        raise HTTPException(422, str(exc))
    ex = extract_text(data, vf.extension, get_settings().OCR_LANGS)
    n = _ingest_text(db, src, ex.text)
    src.verification_status = "verified_text"
    src.verified_at = datetime.now(timezone.utc).date()
    if publication_date:
        src.publication_date = datetime.fromisoformat(publication_date).date()
    audit(db, admin.id, "kb.official_text_upload", "legal_source", src.id, meta=request_meta(request), details={"chunks": n, "file": vf.safe_name})
    db.commit()
    return _source_out(src)


@router.post("/legal-sources/reindex")
def reindex(request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    n = reindex_all(db)
    audit(db, admin.id, "kb.reindex", meta=request_meta(request), details={"chunks": n, "model": get_engine().embedding_model}, commit=True)
    return {"reindexed_chunks": n, "embedding_model": get_engine().embedding_model}


# ------------------------------------------------------------------ portal directory
@router.get("/portals")
def admin_portals(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [portal_out(p) for p in db.scalars(select(OfficialPortal).order_by(OfficialPortal.name))]


@router.post("/portals", status_code=201)
def create_portal(body: PortalIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(OfficialPortal).where(OfficialPortal.slug == body.slug)):
        raise HTTPException(409, "Slug already exists")
    if body.verification_status == "verified" and not (body.verification_source and body.last_verified_at):
        raise HTTPException(422, "A verified entry needs a verification source and date")
    p = OfficialPortal(**body.model_dump())
    db.add(p)
    db.flush()
    audit(db, admin.id, "directory.create", "portal", p.id, meta=request_meta(request))
    db.commit()
    return portal_out(p)


@router.put("/portals/{portal_id}")
def update_portal(portal_id: int, body: PortalIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = db.get(OfficialPortal, portal_id)
    if not p:
        raise HTTPException(404, "Portal not found")
    if body.verification_status == "verified" and not (body.verification_source and body.last_verified_at):
        raise HTTPException(422, "A verified entry needs a verification source and date")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    audit(db, admin.id, "directory.update", "portal", p.id, meta=request_meta(request))
    db.commit()
    return portal_out(p)


@router.post("/jobs/retention")
def run_retention(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    from app.services.retention import apply_retention

    return apply_retention(db, admin.id)


@router.post("/jobs/reminders")
def run_reminders(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return {"sent": send_due_reminders(db)}
