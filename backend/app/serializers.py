"""ORM -> JSON helpers. Kept explicit so private fields never leak by accident."""
from __future__ import annotations

from app.models import (
    CaseRecord,
    Complaint,
    ConsultationRequest,
    Document,
    Evidence,
    Notification,
    OfficialPortal,
    TimelineEvent,
    User,
)
from app.schemas import ProfileOut, UserOut


def user_out(u: User) -> dict:
    return UserOut(
        id=u.id, email=u.email, full_name=u.full_name, role=u.role_name, email_verified=u.email_verified,
        preferred_language=u.preferred_language, is_active=u.is_active, is_demo=u.is_demo, created_at=u.created_at,
        profile=ProfileOut.model_validate(u.profile) if u.profile else None,
    ).model_dump(mode="json")


def user_brief(u: User | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "full_name": u.full_name, "role": u.role_name}


def complaint_out(c: Complaint, *, full: bool = True, include_history: bool = False) -> dict:
    d = {
        "id": c.id,
        "reference_no": c.reference_no,
        "title": c.title,
        "category": c.category.slug if c.category else None,
        "category_name": c.category.name_en if c.category else None,
        "status": c.status,
        "is_demo": c.is_demo,
        "submitted_at": c.submitted_at.isoformat() if c.submitted_at else None,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "assigned_officer": next((user_brief(a.officer) for a in c.assignments if a.active), None),
    }
    if full:
        d.update(
            {
                "description": c.description,
                "incident_date": c.incident_date.isoformat() if c.incident_date else None,
                "location": c.location,
                "involved_party": c.involved_party,
                "preferred_language": c.preferred_language,
                "consent_given": c.consent_given,
                "ai_summary": c.ai_summary,
                "ai_suggested_category": c.ai_suggested_category,
                "ai_next_steps": c.ai_next_steps or [],
                "ai_suggested_portals": c.ai_suggested_portals or [],
                "ai_mode": c.ai_mode,
                "owner": user_brief(c.user),
            }
        )
    if include_history:
        d["history"] = [
            {
                "from_status": h.from_status,
                "to_status": h.to_status,
                "note": h.note,
                "changed_by": user_brief(h.actor),
                "created_at": h.created_at.isoformat(),
            }
            for h in c.history
        ]
    return d


def document_out(d: Document, *, include_text: bool = False) -> dict:
    out = {
        "id": d.id,
        "original_filename": d.original_filename,
        "mime_type": d.mime_type,
        "size_bytes": d.size_bytes,
        "sha256": d.sha256,
        "category": d.category,
        "case_id": d.case_id,
        "complaint_id": d.complaint_id,
        "ocr_used": d.ocr_used,
        "page_count": d.page_count,
        "has_text": bool(d.extracted_text),
        "analysis": d.analysis,
        "analysis_mode": d.analysis_mode,
        "analysis_status": getattr(d, "analysis_status", "none") or "none",
        "uploaded_at": d.uploaded_at.isoformat(),
        "is_demo": d.is_demo,
    }
    if include_text:
        out["extracted_text"] = d.extracted_text
    return out


def event_out(e: TimelineEvent) -> dict:
    return {
        "id": e.id,
        "case_id": e.case_id,
        "title": e.title,
        "event_date": e.event_date.isoformat() if e.event_date else None,
        "date_text": e.date_text,
        "description": e.description,
        "category": e.category,
        "document_id": e.document_id,
        "verification_status": e.verification_status,
        "source": e.source,
        "created_at": e.created_at.isoformat(),
    }


def evidence_out(e: Evidence, *, include_private: bool) -> dict:
    return {
        "id": e.id,
        "case_id": e.case_id,
        "title": e.title,
        "description": e.description,
        "category": e.category,
        "private_notes": e.private_notes if include_private else None,
        "document": document_out(e.document) if e.document and e.document.deleted_at is None else None,
        "event_ids": [ev.id for ev in e.events],
        "created_at": e.created_at.isoformat(),
    }


CASE_FIELDS = (
    "main_issues", "important_dates", "parties", "available_documents", "missing_information",
    "lawyer_questions", "preparation_steps", "unresolved_questions",
)


def case_out(c: CaseRecord, *, full: bool = True) -> dict:
    d = {
        "id": c.id,
        "title": c.title,
        "category": c.category,
        "status": c.status,
        "complaint_id": c.complaint_id,
        "is_demo": c.is_demo,
        "ai_mode": c.ai_mode,
        "ai_generated_at": c.ai_generated_at.isoformat() if c.ai_generated_at else None,
        "user_edited_at": c.user_edited_at.isoformat() if c.user_edited_at else None,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "event_count": len(c.events),
    }
    if full:
        d["situation"] = c.situation
        d["overview"] = c.overview
        for f in CASE_FIELDS:
            d[f] = getattr(c, f) or []
    return d


def consultation_out(c: ConsultationRequest) -> dict:
    return {
        "id": c.id,
        "topic": c.topic,
        "message": c.message,
        "status": c.status,
        "preferred_mode": c.preferred_mode,
        "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
        "case_id": c.case_id,
        "case_title": c.case.title if c.case else None,
        "client": user_brief(c.user),
        "professional": user_brief(c.professional),
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


def notification_out(n: Notification) -> dict:
    return {
        "id": n.id, "type": n.type, "title": n.title, "body": n.body, "link": n.link,
        "read": n.read_at is not None, "emailed": n.emailed, "created_at": n.created_at.isoformat(),
    }


def portal_out(p: OfficialPortal) -> dict:
    return {
        "id": p.id, "slug": p.slug, "name": p.name, "name_ur": p.name_ur, "categories": p.categories or [],
        "jurisdiction": p.jurisdiction, "website": p.website, "complaint_url": p.complaint_url, "phone": p.phone,
        "email": p.email, "address": p.address, "eligibility": p.eligibility, "guidance": p.guidance or [],
        "notes": p.notes, "verification_status": p.verification_status, "verification_source": p.verification_source,
        "last_verified_at": p.last_verified_at.isoformat() if p.last_verified_at else None,
        "supports_direct_submission": p.supports_direct_submission, "is_active": p.is_active,
    }


DRAFT_NOTICE = "AI-generated draft — for professional review. Not legal advice and not a legal filing."


def draft_out(d) -> dict:
    return {
        "id": d.id, "template": d.template, "title": d.title, "content": d.content,
        "fields": d.fields or {}, "language": d.language, "generation_mode": d.generation_mode,
        "case_id": d.case_id, "complaint_id": d.complaint_id, "notice": DRAFT_NOTICE,
        "created_at": d.created_at.isoformat(),
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }


def notification_prefs_out(p) -> dict:
    if p is None:
        return {"complaint_updates": True, "consultation_reminders": True, "pending_tasks": True}
    return {"complaint_updates": p.complaint_updates, "consultation_reminders": p.consultation_reminders,
            "pending_tasks": p.pending_tasks}
