from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_engine.demo import GUIDE, TOPIC_LABEL, classify
from app.core.deps import get_current_user, request_meta, require_roles
from app.core.rate_limit import rate_limit
from app.db import get_db
from app.models import (
    ROLE_CITIZEN,
    CaseAccessGrant,
    CaseRecord,
    Document,
    Evidence,
    TimelineEvent,
    User,
)
from app.schemas import CaseIn, CaseUpdate, EvidenceIn, EvidenceUpdate, GrantIn, TimelineIn, TimelineUpdate
from app.serializers import CASE_FIELDS, case_out, document_out, event_out, evidence_out, user_brief
from app.services.ai import get_engine, log_usage, retrieve
from app.services.audit import audit
from app.services.notify import notify
from app.services.pdf import build_pdf
from app.services.permissions import get_case_for, get_complaint_for, get_document_for, is_verified_professional

router = APIRouter(prefix="/api/cases", tags=["cases"])


def _docs(db: Session, case_id: int) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.case_id == case_id, Document.deleted_at.is_(None)).order_by(Document.uploaded_at)))


def _events(db: Session, case_id: int) -> list[TimelineEvent]:
    evs = list(db.scalars(select(TimelineEvent).where(TimelineEvent.case_id == case_id)))
    return sorted(evs, key=lambda e: (e.event_date or date.max, e.id))


def _apply_prep(case: CaseRecord, prep) -> None:
    case.overview = prep.overview
    case.main_issues = prep.main_issues
    case.important_dates = [d.model_dump() for d in prep.important_dates]
    case.parties = [p.model_dump() for p in prep.parties]
    case.available_documents = prep.available_documents
    case.missing_information = prep.missing_information
    case.lawyer_questions = prep.lawyer_questions
    case.preparation_steps = prep.preparation_steps
    case.unresolved_questions = prep.unresolved_questions


def _generate(db: Session, user: User, case: CaseRecord, language: str) -> None:
    docs = [{"name": d.original_filename, "summary": (d.analysis or {}).get("summary", "")} for d in _docs(db, case.id)]
    res = get_engine().case_preparation(case.situation, docs, language)
    log_usage(db, user.id, "case_preparation", res)
    _apply_prep(case, res.output)
    case.ai_mode = res.mode
    case.ai_generated_at = datetime.now(timezone.utc)
    if not case.category:
        case.category = classify(case.situation)[0]


def _require_ai_consent(user: User) -> None:
    if not (user.profile and user.profile.ai_processing_consent):
        raise HTTPException(status.HTTP_428_PRECONDITION_REQUIRED, "Please consent to AI processing before using AI features.")


# ------------------------------------------------------------------ cases
@router.get("")
def list_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    own = db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id).order_by(CaseRecord.updated_at.desc())).all()
    return [case_out(c, full=False) | {"document_count": len(_docs(db, c.id))} for c in own]


@router.post("", status_code=201, dependencies=[Depends(rate_limit("ai"))])
def create_case(body: CaseIn, request: Request, user: User = Depends(require_roles(ROLE_CITIZEN, "legal_professional")), db: Session = Depends(get_db)):
    if not body.consent_given:
        raise HTTPException(422, "Consent is required before JUSTICE AI processes sensitive case information")
    if body.complaint_id:
        get_complaint_for(db, user, body.complaint_id, write=True)
    case = CaseRecord(user_id=user.id, title=body.title.strip(), situation=body.situation, category=body.category,
                      complaint_id=body.complaint_id, consent_given=True)
    db.add(case)
    db.flush()
    if body.generate:
        _require_ai_consent(user)
        _generate(db, user, case, body.language)
    audit(db, user.id, "case.create", "case", case.id, meta=request_meta(request))
    db.commit()
    return case_out(case)


@router.get("/{case_id}")
def get_case(case_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id)
    owner = case.user_id == user.id
    if not owner:
        audit(db, user.id, "case.view_shared", "case", case.id, sensitive=True, meta=request_meta(request), commit=True)
    out = case_out(case)
    out["is_owner"] = owner
    out["owner"] = user_brief(case.user)
    out["events"] = [event_out(e) for e in _events(db, case.id)]
    grant = None if owner else db.scalar(select(CaseAccessGrant).where(CaseAccessGrant.case_id == case.id, CaseAccessGrant.grantee_id == user.id, CaseAccessGrant.revoked_at.is_(None)))
    can_docs = owner or bool(grant and grant.include_documents)
    out["documents"] = [document_out(d) for d in _docs(db, case.id)] if can_docs else []
    out["evidence"] = [evidence_out(e, include_private=owner) for e in db.scalars(select(Evidence).where(Evidence.case_id == case.id))] if can_docs else []
    if owner:
        out["grants"] = [{"id": g.id, "grantee": user_brief(g.grantee), "include_documents": g.include_documents, "created_at": g.created_at.isoformat()}
                         for g in db.scalars(select(CaseAccessGrant).where(CaseAccessGrant.case_id == case.id, CaseAccessGrant.revoked_at.is_(None)))]
    return out


@router.patch("/{case_id}")
def update_case(case_id: int, body: CaseUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        if k in ("main_issues", "available_documents", "missing_information", "lawyer_questions", "preparation_steps", "unresolved_questions") and v is not None:
            v = [str(x).strip()[:1000] for x in v if str(x).strip()][:50]
        setattr(case, k, v)
    if any(k in data for k in CASE_FIELDS + ("overview",)):
        case.user_edited_at = datetime.now(timezone.utc)
    audit(db, user.id, "case.update", "case", case.id, meta=request_meta(request))
    db.commit()
    return get_case(case.id, request, user, db)


@router.delete("/{case_id}", status_code=204)
def delete_case(case_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    db.delete(case)
    audit(db, user.id, "case.delete", "case", case_id, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)


@router.post("/{case_id}/generate", dependencies=[Depends(rate_limit("ai"))])
def regenerate(case_id: int, request: Request, language: str = "en", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    _require_ai_consent(user)
    _generate(db, user, case, "ur" if language == "ur" else "en")
    audit(db, user.id, "case.generate", "case", case.id, meta=request_meta(request))
    db.commit()
    return get_case(case.id, request, user, db)


# ------------------------------------------------------------------ timeline
@router.post("/{case_id}/timeline", status_code=201)
def add_event(case_id: int, body: TimelineIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    if body.document_id:
        d = get_document_for(db, user, body.document_id, write=True)
        if d.case_id != case.id:
            raise HTTPException(422, "Document does not belong to this case")
    e = TimelineEvent(case_id=case.id, source="user", **body.model_dump())
    db.add(e)
    audit(db, user.id, "timeline.add", "case", case.id, meta=request_meta(request))
    db.commit()
    return event_out(e)


@router.patch("/{case_id}/timeline/{event_id}")
def update_event(case_id: int, event_id: int, body: TimelineUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    e = db.get(TimelineEvent, event_id)
    if not e or e.case_id != case.id:
        raise HTTPException(404, "Event not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(e, k, v)
    audit(db, user.id, "timeline.update", "timeline_event", e.id, meta=request_meta(request))
    db.commit()
    return event_out(e)


@router.delete("/{case_id}/timeline/{event_id}", status_code=204)
def delete_event(case_id: int, event_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    e = db.get(TimelineEvent, event_id)
    if not e or e.case_id != case.id:
        raise HTTPException(404, "Event not found")
    db.delete(e)
    audit(db, user.id, "timeline.delete", "timeline_event", event_id, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)


@router.post("/{case_id}/timeline/extract", dependencies=[Depends(rate_limit("ai"))])
def extract_timeline(case_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """AI proposes events from the situation and each document; they are saved as
    'unverified' with source=ai so the user can confirm, edit or delete them."""
    case = get_case_for(db, user, case_id, write=True)
    _require_ai_consent(user)
    eng = get_engine()
    existing = {(e.event_date, e.title.lower()) for e in case.events}
    created, modes = [], set()
    sources: list[tuple[str, int | None]] = [(case.situation, None)]
    sources += [(d.extracted_text, d.id) for d in _docs(db, case.id) if d.extracted_text]
    for material, doc_id in sources:
        res = eng.timeline(material, user.preferred_language)
        log_usage(db, user.id, "timeline_extraction", res)
        modes.add(res.mode)
        for it in res.output.events:
            try:
                d = date.fromisoformat(it.date) if it.date else None
            except ValueError:
                d = None
            key = (d, it.title.lower())
            if key in existing:
                continue
            existing.add(key)
            cat = it.category if it.category in {"incident", "communication", "payment", "legal", "document", "meeting", "general"} else "general"
            e = TimelineEvent(case_id=case.id, title=it.title[:200], event_date=d, date_text=(it.date_text or "")[:80] or None,
                              description=it.description[:5000], category=cat, document_id=doc_id, source="ai", verification_status="unverified")
            db.add(e)
            created.append(e)
    audit(db, user.id, "timeline.ai_extract", "case", case.id, meta=request_meta(request), details={"created": len(created)})
    db.commit()
    return {"created": [event_out(e) for e in created], "mode": "live" if modes == {"live"} else ("demo" if "demo" in modes else next(iter(modes), "demo")),
            "note": "AI-extracted events are marked 'unverified'. Please review each one."}


# ------------------------------------------------------------------ evidence
def _evidence(db: Session, case: CaseRecord, evidence_id: int) -> Evidence:
    ev = db.get(Evidence, evidence_id)
    if not ev or ev.case_id != case.id:
        raise HTTPException(404, "Evidence not found")
    return ev


def _link_events(db: Session, case: CaseRecord, ids: list[int]) -> list[TimelineEvent]:
    evs = list(db.scalars(select(TimelineEvent).where(TimelineEvent.id.in_(ids), TimelineEvent.case_id == case.id))) if ids else []
    if len(evs) != len(set(ids)):
        raise HTTPException(422, "One or more timeline events do not belong to this case")
    return evs


@router.get("/{case_id}/evidence")
def list_evidence(case_id: int, q: str | None = None, category: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    rows = db.scalars(select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.created_at.desc())).all()
    out = []
    for e in rows:
        if category and e.category != category:
            continue
        if q and q.lower() not in f"{e.title} {e.description} {e.private_notes or ''}".lower():
            continue
        out.append(evidence_out(e, include_private=True))
    return out


@router.post("/{case_id}/evidence", status_code=201)
def add_evidence(case_id: int, body: EvidenceIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    if body.document_id:
        d = get_document_for(db, user, body.document_id, write=True)
        if d.case_id is None:
            d.case_id = case.id
        elif d.case_id != case.id:
            raise HTTPException(422, "Document belongs to another case")
    ev = Evidence(case_id=case.id, title=body.title, description=body.description, category=body.category,
                  private_notes=body.private_notes, document_id=body.document_id)
    ev.events = _link_events(db, case, body.event_ids)
    db.add(ev)
    audit(db, user.id, "evidence.add", "case", case.id, meta=request_meta(request))
    db.commit()
    return evidence_out(ev, include_private=True)


@router.patch("/{case_id}/evidence/{evidence_id}")
def update_evidence(case_id: int, evidence_id: int, body: EvidenceUpdate, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    ev = _evidence(db, case, evidence_id)
    data = body.model_dump(exclude_unset=True)
    if "event_ids" in data:
        ev.events = _link_events(db, case, data.pop("event_ids") or [])
    if data.get("document_id"):
        d = get_document_for(db, user, data["document_id"], write=True)
        if d.case_id not in (None, case.id):
            raise HTTPException(422, "Document belongs to another case")
        d.case_id = case.id
    for k, v in data.items():
        setattr(ev, k, v)
    audit(db, user.id, "evidence.update", "evidence", ev.id, meta=request_meta(request))
    db.commit()
    return evidence_out(ev, include_private=True)


@router.delete("/{case_id}/evidence/{evidence_id}", status_code=204)
def delete_evidence(case_id: int, evidence_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    db.delete(_evidence(db, case, evidence_id))
    audit(db, user.id, "evidence.delete", "evidence", evidence_id, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ sharing with professionals
@router.post("/{case_id}/grants", status_code=201)
def grant_access(case_id: int, body: GrantIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    pro = db.get(User, body.professional_id)
    if not pro or not is_verified_professional(pro):
        raise HTTPException(422, "Access can only be shared with a verified legal professional")
    g = db.scalar(select(CaseAccessGrant).where(CaseAccessGrant.case_id == case.id, CaseAccessGrant.grantee_id == pro.id, CaseAccessGrant.revoked_at.is_(None)))
    if g:
        g.include_documents = body.include_documents
    else:
        g = CaseAccessGrant(case_id=case.id, grantee_id=pro.id, granted_by=user.id, include_documents=body.include_documents)
        db.add(g)
    notify(db, pro, "case_shared", "A case was shared with you", f"{user.full_name} shared “{case.title}”.", f"/app/professional/cases/{case.id}")
    audit(db, user.id, "case.share", "case", case.id, sensitive=True, meta=request_meta(request), details={"grantee": pro.id, "documents": body.include_documents})
    db.commit()
    return {"id": g.id, "grantee": user_brief(pro), "include_documents": g.include_documents}


@router.delete("/{case_id}/grants/{grant_id}", status_code=204)
def revoke_access(case_id: int, grant_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id, write=True)
    g = db.get(CaseAccessGrant, grant_id)
    if not g or g.case_id != case.id:
        raise HTTPException(404, "Grant not found")
    g.revoked_at = datetime.now(timezone.utc)
    audit(db, user.id, "case.unshare", "case", case.id, sensitive=True, meta=request_meta(request), details={"grantee": g.grantee_id})
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ reports
def _report_data(db: Session, case: CaseRecord) -> dict:
    topic = case.category if case.category in GUIDE else classify(case.situation)[0]
    refs = retrieve(db, f"{case.title} {case.situation}", k=4, categories=[topic])
    events = _events(db, case.id)
    docs = _docs(db, case.id)
    return {
        "case": case_out(case),
        "topic_label": TOPIC_LABEL["en"][topic],
        "events": [event_out(e) for e in events],
        "documents": [document_out(d) for d in docs],
        "general_procedures": GUIDE[topic]["en"]["procedures"],
        "references": [{"title": r["source_title"], "jurisdiction": r["jurisdiction"], "url": r["official_url"],
                        "verification_status": r["verification_status"], "verified_at": r["verified_at"]} for r in refs if r["score"] > 0.03],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimers": [
            "This report is not a legal filing and has not been submitted to any court or government department.",
            "It is not a professional legal opinion. AI-generated content may be incomplete or wrong.",
            "Facts are as provided by the user; AI-extracted dates, names and clauses are unverified.",
            "All legal references require verification against official sources by a qualified lawyer.",
        ],
    }


@router.get("/{case_id}/report")
def report_json(case_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _report_data(db, get_case_for(db, user, case_id))


def _event_rows(events: list[dict]) -> list[list[str]]:
    return [[e["event_date"] or (e["date_text"] or "Undated"), e["title"], e["category"], e["verification_status"].replace("_", " ")] for e in events]


@router.get("/{case_id}/briefing.pdf")
def briefing_pdf(case_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id)
    r = _report_data(db, case)
    c = r["case"]
    sections = [
        {"heading": "Case briefing", "paragraphs": [c["overview"] or "—"]},
        {"heading": "Important facts (as stated by the client)", "paragraphs": [case.situation]},
        {"heading": "Main issues", "bullets": c["main_issues"]},
        {"heading": "People and organisations involved", "bullets": [f"{p.get('name')} – {p.get('role')}" for p in c["parties"]]},
        {"heading": "Chronological incident summary", "table": {"header": ["Date", "Event", "Type", "Verification"], "widths": [70, 230, 70, 90], "rows": _event_rows(r["events"])}},
        {"heading": "Questions to ask the lawyer", "bullets": c["lawyer_questions"]},
        {"heading": "Documents to take to the consultation", "bullets": [d["original_filename"] for d in r["documents"]] + [x for x in c["available_documents"] if x not in {d["original_filename"] for d in r["documents"]}]},
        {"heading": "Unresolved concerns", "bullets": c["unresolved_questions"]},
        {"heading": "Additional information checklist", "bullets": c["missing_information"]},
    ]
    pdf = build_pdf(f"Consultation briefing – {case.title}", f"Prepared for {case.user.full_name} · {r['topic_label']}", sections, footer_ref=f"Case #{case.id}")
    audit(db, user.id, "case.briefing_pdf", "case", case.id, meta=request_meta(request), commit=True)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="case-{case.id}-briefing.pdf"'})


@router.get("/{case_id}/report.pdf")
def report_pdf(case_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    case = get_case_for(db, user, case_id)
    r = _report_data(db, case)
    c = r["case"]
    sections = [
        {"heading": "1. Case details (user-provided)", "table": {"header": ["Field", "Value"], "widths": [120, 340], "rows": [
            ["Title", case.title], ["Category", r["topic_label"]], ["Status", case.status], ["Created", case.created_at.strftime("%d %b %Y")]]},
         "paragraphs": [case.situation]},
        {"heading": f"2. AI-generated summary ({'live AI' if case.ai_mode == 'live' else 'demo mode'}{', edited by user' if case.user_edited_at else ''})",
         "paragraphs": [c["overview"] or "Not generated"], "bullets": c["main_issues"]},
        {"heading": "3. Incident timeline", "table": {"header": ["Date", "Event", "Type", "Verification"], "widths": [70, 230, 70, 90], "rows": _event_rows(r["events"])}},
        {"heading": "4. Document inventory", "table": {"header": ["File", "Category", "Uploaded", "Size"], "widths": [220, 80, 90, 70],
                                                    "rows": [[d["original_filename"], d["category"], d["uploaded_at"][:10], f"{round(d['size_bytes'] / 1024)} KB"] for d in r["documents"]]}},
        {"heading": "5. Questions for a qualified lawyer", "bullets": c["lawyer_questions"]},
        {"heading": "6. General procedural information (editorial, not case-specific)", "bullets": r["general_procedures"]},
        {"heading": "7. References requiring verification", "bullets": [
            f"{x['title']} ({x['jurisdiction']}) – status: {x['verification_status'].replace('_', ' ')}" + (f" – {x['url']}" if x["url"] else "") for x in r["references"]]},
        {"heading": "8. Important disclaimers", "bullets": r["disclaimers"]},
    ]
    pdf = build_pdf(f"Legal preparation report – {case.title}", f"Prepared for {case.user.full_name}", sections, footer_ref=f"Case #{case.id}")
    audit(db, user.id, "case.report_pdf", "case", case.id, meta=request_meta(request), commit=True)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="case-{case.id}-report.pdf"'})
