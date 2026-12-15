from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, request_meta, require_roles
from app.core.security import hash_password, verify_password
from app.db import get_db
from app.models import (
    ROLE_PROFESSIONAL,
    AIConversation,
    CaseRecord,
    Complaint,
    Document,
    Notification,
    Role,
    User,
    UserProfile,
)
from app.schemas import ChangePasswordIn, ProfessionalVerificationIn, ProfileUpdate
from app.serializers import case_out, complaint_out, document_out, user_out
from app.services.audit import audit
from app.services.notify import notify
from app.services.storage import delete_file

router = APIRouter(prefix="/api/users", tags=["users"])


@router.patch("/me")
def update_me(body: ProfileUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if user.profile is None:
        user.profile = UserProfile()
    for k in ("full_name", "preferred_language"):
        if k in data and data[k] is not None:
            setattr(user, k, data.pop(k))
        else:
            data.pop(k, None)
    if "ai_processing_consent" in data:
        user.profile.ai_processing_consent_at = datetime.now(timezone.utc) if data["ai_processing_consent"] else None
        audit(db, user.id, "privacy.ai_consent_" + ("given" if data["ai_processing_consent"] else "withdrawn"), "user", user.id, meta=request_meta(request))
    for k, v in data.items():
        setattr(user.profile, k, v)
    db.commit()
    return user_out(user)


@router.post("/me/password")
def change_password(body: ChangePasswordIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    notify(db, user, "security", "Your password was changed", "If this wasn't you, reset your password immediately.", "/app/profile")
    audit(db, user.id, "auth.password_changed", "user", user.id, meta=request_meta(request))
    db.commit()
    return {"message": "Password changed"}


@router.post("/me/professional-verification")
def request_professional_verification(body: ProfessionalVerificationIn, request: Request,
                                      user: User = Depends(require_roles(ROLE_PROFESSIONAL)), db: Session = Depends(get_db)):
    p = user.profile or UserProfile()
    user.profile = p
    p.bar_council, p.bar_enrollment_no, p.specializations = body.bar_council, body.bar_enrollment_no, body.specializations
    p.professional_status = "pending"
    admins = db.scalars(select(User).join(Role).where(Role.name == "administrator", User.is_active.is_(True))).all()
    for a in admins:
        notify(db, a, "admin", "Professional verification requested", f"{user.full_name} submitted bar enrolment details.", "/app/admin/professionals", email=False)
    audit(db, user.id, "professional.verification_requested", "user", user.id, meta=request_meta(request))
    db.commit()
    return user_out(user)


@router.get("/professionals")
def list_verified_professionals(specialization: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = (select(User).join(Role).join(UserProfile, UserProfile.user_id == User.id)
         .where(Role.name == ROLE_PROFESSIONAL, UserProfile.professional_status == "verified", User.is_active.is_(True)))
    out = []
    for u in db.scalars(q).all():
        specs = u.profile.specializations or []
        if specialization and specialization not in specs:
            continue
        out.append({"id": u.id, "full_name": u.full_name, "city": u.profile.city, "bar_council": u.profile.bar_council,
                    "specializations": specs, "bio": u.profile.bio, "is_demo": u.is_demo})
    return out


@router.get("/me/export")
def export_my_data(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Machine-readable export of the user's own data (data portability)."""
    audit(db, user.id, "privacy.data_export", "user", user.id, meta=request_meta(request), commit=True)
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": user_out(user),
        "complaints": [complaint_out(c, include_history=True) for c in db.scalars(select(Complaint).where(Complaint.user_id == user.id))],
        "cases": [case_out(c) for c in db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id))],
        "documents": [document_out(d) for d in db.scalars(select(Document).where(Document.owner_id == user.id, Document.deleted_at.is_(None)))],
        "conversations": [
            {"id": cv.id, "title": cv.title, "messages": [{"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in cv.messages]}
            for cv in db.scalars(select(AIConversation).where(AIConversation.user_id == user.id))
        ],
    }


@router.delete("/me")
def delete_my_account(request: Request, password: str = Body(..., embed=True), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Right to erasure: removes files, cases, conversations and anonymises the account.
    Complaints are anonymised (not deleted) only if they are under official review."""
    if not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password is incorrect")
    for d in db.scalars(select(Document).where(Document.owner_id == user.id)).all():
        delete_file(d.stored_filename)
        db.delete(d)
    for c in db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id)).all():
        db.delete(c)
    for cv in db.scalars(select(AIConversation).where(AIConversation.user_id == user.id)).all():
        db.delete(cv)
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id)).all():
        db.delete(n)
    for c in db.scalars(select(Complaint).where(Complaint.user_id == user.id)).all():
        if c.status in ("draft", "withdrawn", "closed", "resolved"):
            db.delete(c)
        else:
            c.description = "[removed at user's request]"
            c.involved_party = None
            c.location = None
    audit(db, user.id, "privacy.account_deleted", "user", user.id, meta=request_meta(request))
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.full_name = "Deleted user"
    user.is_active = False
    user.deleted_at = datetime.now(timezone.utc)
    user.password_hash = "!"
    if user.profile:
        db.delete(user.profile)
    db.commit()
    return {"message": "Your account and personal data have been deleted."}
