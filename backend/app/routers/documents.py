from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, request_meta
from app.core.rate_limit import rate_limit
from app.db import get_db
from app.models import Document, User
from app.serializers import document_out
from app.services.ai import get_engine, log_usage
from app.services.audit import audit
from app.services.notify import notify
from app.services.permissions import get_case_for, get_complaint_for, get_document_for
from app.services.storage import delete_file, path_for, save_bytes
from document_processor.extract import extract_text
from document_processor.validation import UploadRejected, validate_upload

router = APIRouter(prefix="/api/documents", tags=["documents"])
CATEGORIES = {"general", "contract", "receipt", "correspondence", "identity", "court", "property", "employment", "screenshot", "medical", "financial", "other"}


def _analyze(db: Session, user: User, d: Document) -> None:
    if not d.extracted_text or len(d.extracted_text.strip()) < 20:
        d.analysis = {"summary": "No readable text was extracted from this file, so it could not be analysed.",
                      "cautions": ["Upload a clearer scan or a text-based PDF for analysis."]}
        d.analysis_mode = "none"
        return
    res = get_engine().document_analysis(d.extracted_text, d.original_filename, user.preferred_language)
    log_usage(db, user.id, "document_analysis", res)
    d.analysis = {**res.output.model_dump(), "disclaimer": "AI-extracted information is not verified evidence."}
    d.analysis_mode = res.mode


def _analyze_in_background(doc_id: int, user_id: int) -> None:
    """Background document analysis with its own session; status tracked on the row."""
    from app.db import SessionLocal

    with SessionLocal() as db:
        d = db.get(Document, doc_id)
        user = db.get(User, user_id)
        if d is None or user is None or d.deleted_at is not None:
            return
        d.analysis_status = "processing"
        db.commit()
        try:
            _analyze(db, user, d)
            d.analysis_status = "completed"
        except Exception:  # keep the upload; analysis can be retried from the UI
            db.rollback()
            d = db.get(Document, doc_id)
            if d is not None:
                d.analysis_status = "failed"
        db.commit()


def _require_consent(user: User) -> None:
    if not (user.profile and user.profile.ai_processing_consent):
        raise HTTPException(status.HTTP_428_PRECONDITION_REQUIRED, "Please consent to AI processing before requesting document analysis.")


@router.post("", status_code=201, dependencies=[Depends(rate_limit("ai"))])
async def upload(
    request: Request,
    file: UploadFile = File(...),
    case_id: int | None = Form(None),
    complaint_id: int | None = Form(None),
    category: str = Form("general"),
    analyze: bool = Form(False),
    analyze_in_background: bool = Form(False),
    background_tasks: BackgroundTasks = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    if category not in CATEGORIES:
        raise HTTPException(422, f"Unknown document category. Use one of: {', '.join(sorted(CATEGORIES))}")
    complaint = None
    if case_id is not None:
        get_case_for(db, user, case_id, write=True)
    if complaint_id is not None:
        complaint = get_complaint_for(db, user, complaint_id, write=True)
        if complaint.status in ("closed", "withdrawn"):
            raise HTTPException(409, "Documents cannot be added to a closed or withdrawn complaint")
    max_bytes = s.MAX_UPLOAD_MB * 1024 * 1024
    data = await file.read(max_bytes + 1)
    try:
        vf = validate_upload(file.filename or "upload", data, max_bytes)
    except UploadRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    stored, sha = save_bytes(data, vf.extension)
    ex = extract_text(data, vf.extension, s.OCR_LANGS)
    d = Document(owner_id=user.id, case_id=case_id, complaint_id=complaint_id, original_filename=vf.safe_name, stored_filename=stored,
                 mime_type=vf.mime_type, size_bytes=len(data), sha256=sha, category=category, extracted_text=ex.text or None,
                 ocr_used=ex.ocr_used, page_count=ex.page_count)
    db.add(d)
    db.flush()
    if analyze:
        _require_consent(user)
        if analyze_in_background and background_tasks is not None:
            d.analysis_status = "pending"
            background_tasks.add_task(_analyze_in_background, d.id, user.id)
        else:
            _analyze(db, user, d)
            d.analysis_status = "completed"
    notify(db, user, "document_uploaded", "Document uploaded", f"“{d.original_filename}” was uploaded securely.", f"/app/documents?open={d.id}", email=False)
    if complaint:
        for a in complaint.assignments:
            if a.active:
                notify(db, a.officer_id, "complaint_document", f"New document on {complaint.reference_no}", d.original_filename, f"/app/officer/complaints/{complaint.id}")
    audit(db, user.id, "document.upload", "document", d.id, meta=request_meta(request),
          details={"sha256": sha, "size": len(data), "ocr": ex.ocr_used, "warnings": ex.warnings})
    db.commit()
    out = document_out(d)
    out["warnings"] = ex.warnings
    return out


@router.get("")
def list_documents(case_id: int | None = None, complaint_id: int | None = None, category: str | None = None, q: str | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Document).where(Document.owner_id == user.id, Document.deleted_at.is_(None))
    if case_id is not None:
        stmt = stmt.where(Document.case_id == case_id)
    if complaint_id is not None:
        stmt = stmt.where(Document.complaint_id == complaint_id)
    if category:
        stmt = stmt.where(Document.category == category)
    if q:
        like = f"%{q[:100]}%"
        stmt = stmt.where(or_(Document.original_filename.ilike(like), Document.extracted_text.ilike(like)))
    out = []
    for d in db.scalars(stmt.order_by(Document.uploaded_at.desc())):
        row = document_out(d)
        if q and d.extracted_text:
            m = re.search(re.escape(q[:100]), d.extracted_text, re.I)
            if m:
                a, b = max(0, m.start() - 80), min(len(d.extracted_text), m.end() + 80)
                row["match_snippet"] = ("…" if a else "") + d.extracted_text[a:b].replace("\n", " ") + ("…" if b < len(d.extracted_text) else "")
        out.append(row)
    return out


@router.get("/{doc_id}")
def get_document(doc_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_document_for(db, user, doc_id)
    if d.owner_id != user.id:
        audit(db, user.id, "document.view_shared", "document", d.id, sensitive=True, meta=request_meta(request), commit=True)
    return document_out(d, include_text=True)


@router.get("/{doc_id}/file")
def download(doc_id: int, request: Request, inline: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_document_for(db, user, doc_id)
    audit(db, user.id, "document.download" if not inline else "document.preview", "document", d.id,
          sensitive=d.owner_id != user.id, meta=request_meta(request), commit=True)
    disp = "inline" if inline else "attachment"
    return FileResponse(path_for(d.stored_filename), media_type=d.mime_type,
                        headers={"Content-Disposition": f'{disp}; filename="{d.original_filename}"',
                                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{doc_id}/analyze", dependencies=[Depends(rate_limit("ai"))])
def analyze(doc_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_document_for(db, user, doc_id, write=True)
    _require_consent(user)
    _analyze(db, user, d)
    d.analysis_status = "completed"
    audit(db, user.id, "document.analyze", "document", d.id, meta=request_meta(request))
    db.commit()
    return document_out(d, include_text=True)


@router.patch("/{doc_id}")
def update_document(doc_id: int, request: Request, category: str | None = None, case_id: int | None = None,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_document_for(db, user, doc_id, write=True)
    if category:
        if category not in CATEGORIES:
            raise HTTPException(422, "Unknown category")
        d.category = category
    if case_id is not None:
        if case_id == 0:
            d.case_id = None
        else:
            get_case_for(db, user, case_id, write=True)
            d.case_id = case_id
    audit(db, user.id, "document.update", "document", d.id, meta=request_meta(request))
    db.commit()
    return document_out(d)


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_document_for(db, user, doc_id, write=True)
    delete_file(d.stored_filename)
    d.deleted_at = datetime.now(timezone.utc)
    d.extracted_text = None
    d.analysis = None
    audit(db, user.id, "document.delete", "document", d.id, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)
