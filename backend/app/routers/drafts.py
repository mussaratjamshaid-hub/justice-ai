"""AI Legal Document Generator endpoints (/api/drafts).

Owner-only CRUD (404 pattern, ids cannot be probed). Drafts are editable
template documents generated from user-supplied fields and the user's own
case/complaint records; they never contain fabricated legal citations and
are always marked for professional review.
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, request_meta
from app.db import get_db
from app.models import LegalDraft, User
from app.schemas import DraftGenerateIn, DraftUpdate
from app.serializers import draft_out
from app.services.audit import audit
from app.services.drafts import NOTICE, TEMPLATES, draft_to_docx, generate_draft
from app.services.pdf import build_pdf
from app.services.permissions import get_case_for, get_complaint_for, not_found

router = APIRouter(prefix="/api/drafts", tags=["drafts"])


def _own_draft(db: Session, user: User, draft_id: int) -> LegalDraft:
    d = db.get(LegalDraft, draft_id)
    if not d or d.user_id != user.id:
        raise not_found("Draft")
    return d


def _filename(title: str, ext: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()[:60] or "draft"
    return f"{slug}.{ext}"


@router.get("/templates")
def list_templates(user: User = Depends(get_current_user)):
    return {"templates": TEMPLATES, "notice": NOTICE,
            "note": "Drafts are generated from your own information. They contain no invented legal provisions or citations; missing details are left as [placeholders]."}


@router.get("")
def list_drafts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(LegalDraft).where(LegalDraft.user_id == user.id)
                      .order_by(LegalDraft.updated_at.desc())).all()
    return [draft_out(d) for d in rows]


@router.post("/generate", status_code=201)
def generate(body: DraftGenerateIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, body.case_id, write=True) if body.case_id else None
    complaint = get_complaint_for(db, user, body.complaint_id, write=True) if body.complaint_id else None
    fields = {k: (v or "")[:4000] for k, v in (body.fields or {}).items()}
    title, content = generate_draft(body.template, user_name=user.full_name, fields=fields,
                                    case=case, complaint=complaint, language=body.language)
    d = LegalDraft(user_id=user.id, case_id=body.case_id, complaint_id=body.complaint_id,
                   template=body.template, title=(body.title or title)[:200], content=content,
                   fields=fields, language=body.language, generation_mode="template")
    db.add(d)
    db.flush()
    audit(db, user.id, "draft.generate", "legal_draft", d.id, meta=request_meta(request),
          details={"template": body.template})
    db.commit()
    db.refresh(d)
    return draft_out(d)


@router.get("/{draft_id}")
def get_draft(draft_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return draft_out(_own_draft(db, user, draft_id))


@router.patch("/{draft_id}")
def update_draft(draft_id: int, body: DraftUpdate, request: Request,
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    if body.title is not None:
        d.title = body.title
    if body.content is not None:
        d.content = body.content
    audit(db, user.id, "draft.update", "legal_draft", d.id, meta=request_meta(request))
    db.commit()
    db.refresh(d)
    return draft_out(d)


@router.delete("/{draft_id}", status_code=204)
def delete_draft(draft_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    audit(db, user.id, "draft.delete", "legal_draft", d.id, meta=request_meta(request))
    db.delete(d)
    db.commit()
    return Response(status_code=204)


@router.get("/{draft_id}/export.pdf")
def export_pdf(draft_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    paragraphs = [ln for ln in d.content.split("\n")]
    pdf = build_pdf(d.title, f"Template: {d.template.replace('_', ' ')} · {NOTICE}",
                    [{"heading": "Draft", "paragraphs": paragraphs}],
                    disclaimer=NOTICE + " Verify all facts, names, dates and amounts before use. "
                               "JUSTICE AI is not a lawyer and this draft has not been filed anywhere.",
                    footer_ref=f"Draft #{d.id}")
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{_filename(d.title, "pdf")}"',
                             "Cache-Control": "private, no-store"})


@router.get("/{draft_id}/export.docx")
def export_docx(draft_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _own_draft(db, user, draft_id)
    data = draft_to_docx(d.title, d.content)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{_filename(d.title, "docx")}"',
                             "Cache-Control": "private, no-store"})
