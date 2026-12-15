"""Idempotent seeding of reference data (+ optional, clearly-flagged demo data)."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ROOT_DIR, get_settings
from app.core.security import hash_password
from app.models import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_CITIZEN,
    ROLE_OFFICER,
    ROLE_PROFESSIONAL,
    CaseRecord,
    Complaint,
    ComplaintAssignment,
    ComplaintCategory,
    ComplaintStatusHistory,
    LegalChunk,
    LegalSource,
    OfficialPortal,
    Role,
    TimelineEvent,
    User,
    UserProfile,
)
from app.services.ai import index_source

log = logging.getLogger("justice_ai.seed")
KB = ROOT_DIR / "legal_knowledge_base"

CATEGORIES = [
    ("workplace", "Workplace complaints", "کام کی جگہ سے متعلق شکایات"),
    ("consumer", "Consumer complaints", "صارف شکایات"),
    ("property", "Property-related complaints", "جائیداد سے متعلق شکایات"),
    ("family", "Family-related concerns", "خاندانی معاملات"),
    ("cybercrime", "Cybercrime concerns", "سائبر جرائم"),
    ("harassment", "Harassment reports", "ہراسانی کی رپورٹس"),
    ("financial", "Financial disputes", "مالی تنازعات"),
    ("other", "Other legal concerns", "دیگر قانونی معاملات"),
]

ROLE_DESC = {
    ROLE_CITIZEN: "Citizen / user",
    ROLE_PROFESSIONAL: "Legal professional",
    ROLE_OFFICER: "Complaint officer",
    ROLE_ADMIN: "Administrator",
}

DEMO_PASSWORD = "Demo@12345"
DEMO_USERS = [
    ("citizen@demo.justice-ai.pk", "Ayesha Khan (Demo)", ROLE_CITIZEN),
    ("lawyer@demo.justice-ai.pk", "Adv. Bilal Ahmed (Demo)", ROLE_PROFESSIONAL),
    ("officer@demo.justice-ai.pk", "Sana Iqbal (Demo Officer)", ROLE_OFFICER),
    ("admin@demo.justice-ai.pk", "Platform Admin (Demo)", ROLE_ADMIN),
]


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def seed_reference(db: Session) -> None:
    for r in ALL_ROLES:
        if not db.scalar(select(Role).where(Role.name == r)):
            db.add(Role(name=r, description=ROLE_DESC[r]))
    for slug, en, ur in CATEGORIES:
        if not db.scalar(select(ComplaintCategory).where(ComplaintCategory.slug == slug)):
            db.add(ComplaintCategory(slug=slug, name_en=en, name_ur=ur))
    db.flush()

    for p in json.loads((KB / "portals.json").read_text(encoding="utf-8")):
        if db.scalar(select(OfficialPortal).where(OfficialPortal.slug == p["slug"])):
            continue
        db.add(OfficialPortal(**{**p, "last_verified_at": _d(p.get("last_verified_at"))}))

    data = json.loads((KB / "sources.json").read_text(encoding="utf-8"))
    new_sources = []
    for s in data["sources"]:
        if db.scalar(select(LegalSource).where(LegalSource.slug == s["slug"])):
            continue
        note = s.pop("scope_note")
        src = LegalSource(**{**s, "verified_at": _d(s.get("verified_at"))})
        src.chunks.append(
            LegalChunk(chunk_index=0, heading="Scope note (editorial summary – not statutory text)", content=note, is_official_text=False)
        )
        db.add(src)
        new_sources.append(src)
    db.flush()
    for src in new_sources:
        index_source(db, src)
    db.commit()


def _user(db: Session, email: str, name: str, role: str) -> User:
    u = db.scalar(select(User).where(User.email == email))
    if u:
        return u
    role_obj = db.scalar(select(Role).where(Role.name == role))
    u = User(email=email, full_name=name, password_hash=hash_password(DEMO_PASSWORD), role_id=role_obj.id,
             email_verified=True, is_demo=True)
    u.profile = UserProfile(city="Lahore", province="Punjab", ai_processing_consent=True,
                            ai_processing_consent_at=datetime.now(timezone.utc))
    if role == ROLE_PROFESSIONAL:
        u.profile.bar_council = "Punjab Bar Council (demo)"
        u.profile.bar_enrollment_no = "DEMO-0001"
        u.profile.specializations = ["employment", "consumer", "family"]
        u.profile.professional_status = "verified"
    db.add(u)
    db.flush()
    return u


def seed_demo(db: Session) -> None:
    if db.scalar(select(User).where(User.email == DEMO_USERS[0][0])):
        return
    users = {role: _user(db, e, n, role) for e, n, role in DEMO_USERS}
    citizen, officer = users[ROLE_CITIZEN], users[ROLE_OFFICER]
    cats = {c.slug: c for c in db.scalars(select(ComplaintCategory)).all()}
    now = datetime.now(timezone.utc)
    samples = [
        ("Salary withheld for three months", "workplace", "under_review",
         "My employer Crescent Textiles Pvt Ltd has not paid my salary of Rs. 65,000 since August 2026. HR keeps promising payment but nothing in writing."),
        ("Defective refrigerator not replaced", "consumer", "submitted",
         "I bought a refrigerator on 2 October 2026 from a shop in Lahore. It stopped cooling within a week and the seller refuses to honour the warranty."),
        ("Fake social media account using my photos", "cybercrime", "resolved",
         "Someone created a fake Instagram account with my pictures on 15 September 2026 and is messaging my contacts."),
        ("Landlord withholding security deposit", "property", "draft",
         "I vacated a rented flat on 30 June 2026 but the landlord has not returned the Rs. 100,000 security deposit."),
    ]
    for i, (title, cat, status, desc) in enumerate(samples, start=1):
        created = now - timedelta(days=22 - i * 3)
        sub = created + timedelta(hours=2)
        c = Complaint(reference_no=f"JAI-DEMO-{i:04d}", user_id=citizen.id, category_id=cats[cat].id, title=title,
                      description=desc, status=status, consent_given=True, consent_at=now, is_demo=True,
                      location="Lahore, Punjab", preferred_language="en",
                      ai_summary="[Demo sample] " + desc[:160], ai_mode="demo",
                      ai_next_steps=["This is demo sample data shipped with JUSTICE AI."],
                      submitted_at=None if status == "draft" else sub, created_at=created)
        db.add(c)
        db.flush()
        db.add(ComplaintStatusHistory(complaint_id=c.id, from_status=None, to_status="draft", changed_by=citizen.id, note="Created (demo data)", created_at=created))
        if status != "draft":
            db.add(ComplaintStatusHistory(complaint_id=c.id, from_status="draft", to_status="submitted", changed_by=citizen.id, created_at=sub))
            db.add(ComplaintAssignment(complaint_id=c.id, officer_id=officer.id, assigned_by=users[ROLE_ADMIN].id))
        if status in ("under_review", "resolved"):
            db.add(ComplaintStatusHistory(complaint_id=c.id, from_status="submitted", to_status="under_review", changed_by=officer.id, created_at=sub + timedelta(days=1)))
        if status == "resolved":
            db.add(ComplaintStatusHistory(complaint_id=c.id, from_status="under_review", to_status="resolved", changed_by=officer.id,
                                          note="Guided complainant to the NCCIA official portal (demo).", created_at=sub + timedelta(days=3)))

    case = CaseRecord(user_id=citizen.id, title="Unpaid salary – Crescent Textiles (demo)", category="employment", is_demo=True, consent_given=True,
                      situation="I joined Crescent Textiles Pvt Ltd on 1 March 2024 as an accounts officer. My salary of Rs. 65,000 has not been paid since August 2026. On 5 October 2026 I emailed HR. On 20 October 2026 my manager Mr. Kamran Ali told me verbally I might be let go.",
                      overview="[Demo sample] Employment matter about unpaid wages and a possible termination.",
                      main_issues=["Unpaid salary since August 2026", "Possible termination without notice"],
                      important_dates=[{"date": "2024-03-01", "description": "Joined employer"}, {"date": "2026-10-05", "description": "Emailed HR"}],
                      parties=[{"name": "Crescent Textiles Pvt Ltd", "role": "Employer"}, {"name": "Mr. Kamran Ali", "role": "Manager"}],
                      available_documents=["Appointment letter", "Salary slips (to Jul 2026)"],
                      missing_information=["Copy of employment contract", "Bank statements showing last salary credit"],
                      lawyer_questions=["Which forum handles unpaid wages for my type of employer in Punjab?", "Is there a time limit for a wage claim?"],
                      preparation_steps=["Collect salary slips and bank statements", "Keep the HR email thread"],
                      unresolved_questions=["Whether the employer's establishment is covered by provincial labour laws"],
                      ai_mode="demo", ai_generated_at=now)
    db.add(case)
    db.flush()
    for d, t, cat in [(date(2024, 3, 1), "Joined Crescent Textiles", "incident"), (date(2026, 8, 31), "August salary not paid", "payment"),
                      (date(2026, 10, 5), "Emailed HR about unpaid salary", "communication"), (date(2026, 10, 20), "Manager mentions possible termination", "communication")]:
        db.add(TimelineEvent(case_id=case.id, title=t, event_date=d, category=cat, source="user", verification_status="user_confirmed", description="Demo sample event"))
    db.commit()
    log.info("Seeded demo accounts (password %s) and sample data", DEMO_PASSWORD)


def run_seed(db: Session) -> None:
    seed_reference(db)
    if get_settings().SEED_DEMO_DATA:
        seed_demo(db)
