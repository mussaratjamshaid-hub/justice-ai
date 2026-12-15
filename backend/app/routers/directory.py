from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import LegalSource, OfficialPortal
from app.serializers import portal_out

router = APIRouter(prefix="/api/directory", tags=["directory"])


@router.get("/portals")
def list_portals(category: str | None = None, q: str | None = None, jurisdiction: str | None = None,
                 verified_only: bool = False, db: Session = Depends(get_db)):
    stmt = select(OfficialPortal).where(OfficialPortal.is_active.is_(True))
    if q:
        like = f"%{q[:100]}%"
        stmt = stmt.where(or_(OfficialPortal.name.ilike(like), OfficialPortal.eligibility.ilike(like), OfficialPortal.name_ur.ilike(like)))
    if jurisdiction:
        stmt = stmt.where(OfficialPortal.jurisdiction.ilike(f"%{jurisdiction[:40]}%"))
    if verified_only:
        stmt = stmt.where(OfficialPortal.verification_status == "verified")
    rows = [portal_out(p) for p in db.scalars(stmt.order_by(OfficialPortal.verification_status.desc(), OfficialPortal.name))]
    if category:
        rows = [r for r in rows if category in r["categories"]]
    return rows


@router.get("/portals/{slug}")
def get_portal(slug: str, db: Session = Depends(get_db)):
    p = db.scalar(select(OfficialPortal).where(OfficialPortal.slug == slug, OfficialPortal.is_active.is_(True)))
    if not p:
        raise HTTPException(404, "Portal not found")
    return portal_out(p)


@router.get("/legal-sources")
def legal_sources(category: str | None = None, db: Session = Depends(get_db)):
    rows = db.scalars(select(LegalSource).where(LegalSource.is_active.is_(True)).order_by(LegalSource.jurisdiction, LegalSource.year)).all()
    out = []
    for s in rows:
        if category and category not in (s.categories or []):
            continue
        out.append({"id": s.id, "slug": s.slug, "title": s.title, "jurisdiction": s.jurisdiction, "source_type": s.source_type,
                    "year": s.year, "categories": s.categories, "official_url": s.official_url, "publisher": s.publisher,
                    "verification_status": s.verification_status, "verified_at": s.verified_at.isoformat() if s.verified_at else None,
                    "notes": s.notes, "chunks": len(s.chunks), "scope_note": s.chunks[0].content if s.chunks and not s.chunks[0].is_official_text else None})
    return out
