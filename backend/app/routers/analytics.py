"""Advanced analytics over real database records (/api/analytics).

Citizens/professionals/officers see only their own data; administrators see
platform-wide aggregates plus an admin performance summary. No sample or
invented numbers: every figure is counted from stored rows.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_admin
from app.db import get_db
from app.models import (
    ROLE_ADMIN,
    AIUsageLog,
    CaseRecord,
    Complaint,
    ComplaintAssignment,
    ConsultationRequest,
    Document,
    User,
)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _month_buckets(months: int) -> list[tuple[str, int, int]]:
    now = datetime.now(timezone.utc)
    out = []
    for i in range(months - 1, -1, -1):
        y, m = now.year, now.month - i
        while m <= 0:
            m += 12
            y -= 1
        out.append((datetime(y, m, 1).strftime("%b %Y"), y, m))
    return out


def _aggregate(db: Session, complaints: list[Complaint], cases: list[CaseRecord],
               consultations: list[ConsultationRequest], months: int) -> dict:
    by_status: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for c in complaints:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        k = c.category.name_en if c.category else "Uncategorised"
        by_category[k] = by_category.get(k, 0) + 1
    case_status: dict[str, int] = {}
    for c in cases:
        case_status[c.status] = case_status.get(c.status, 0) + 1
    cons_status: dict[str, int] = {}
    for c in consultations:
        cons_status[c.status] = cons_status.get(c.status, 0) + 1

    def in_month(ts, y, m):
        return ts is not None and ts.year == y and ts.month == m

    trend = [{"month": label,
              "complaints": sum(1 for c in complaints if in_month(c.created_at, y, m)),
              "submitted": sum(1 for c in complaints if in_month(c.submitted_at, y, m)),
              "cases": sum(1 for c in cases if in_month(c.created_at, y, m))}
             for label, y, m in _month_buckets(months)]
    resolved = by_status.get("resolved", 0) + by_status.get("closed", 0)
    submitted_total = sum(v for k, v in by_status.items() if k != "draft")
    return {
        "totals": {"complaints": len(complaints), "submitted": submitted_total,
                   "drafts": by_status.get("draft", 0), "resolved_or_closed": resolved,
                   "cases": len(cases), "consultations": len(consultations),
                   "resolution_rate_pct": round(100 * resolved / submitted_total, 1) if submitted_total else None},
        "complaints_by_category": [{"category": k, "count": v} for k, v in sorted(by_category.items(), key=lambda x: -x[1])],
        "complaints_by_status": [{"status": k, "count": v} for k, v in sorted(by_status.items(), key=lambda x: -x[1])],
        "cases_by_status": [{"status": k, "count": v} for k, v in sorted(case_status.items(), key=lambda x: -x[1])],
        "consultations_by_status": [{"status": k, "count": v} for k, v in sorted(cons_status.items(), key=lambda x: -x[1])],
        "monthly_trend": trend,
    }


@router.get("/overview")
def overview(months: int = 12, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    months = min(max(months, 1), 24)
    if user.role_name == ROLE_ADMIN:
        complaints = db.scalars(select(Complaint)).all()
        cases = db.scalars(select(CaseRecord)).all()
        consultations = db.scalars(select(ConsultationRequest)).all()
        scope = "platform"
    else:
        complaints = db.scalars(select(Complaint).where(Complaint.user_id == user.id)).all()
        cases = db.scalars(select(CaseRecord).where(CaseRecord.user_id == user.id)).all()
        consultations = db.scalars(select(ConsultationRequest).where(
            (ConsultationRequest.user_id == user.id) | (ConsultationRequest.professional_id == user.id))).all()
        scope = "own"
    out = _aggregate(db, complaints, cases, consultations, months)
    out["scope"] = scope
    out["generated_at"] = datetime.now(timezone.utc).isoformat()
    return out


@router.get("/admin")
def admin_performance(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    since_30 = now - timedelta(days=30)
    complaints = db.scalars(select(Complaint)).all()
    cases = db.scalars(select(CaseRecord)).all()
    consultations = db.scalars(select(ConsultationRequest)).all()
    base = _aggregate(db, complaints, cases, consultations, 12)
    active_assignments = db.scalar(select(func.count()).select_from(ComplaintAssignment)
                                   .where(ComplaintAssignment.active.is_(True))) or 0
    unassigned = sum(1 for c in complaints if c.status in ("submitted", "under_review")
                     and not any(a.active for a in c.assignments))
    ai_calls_30 = db.scalar(select(func.count()).select_from(AIUsageLog)
                            .where(AIUsageLog.created_at >= since_30)) or 0
    ai_failures_30 = db.scalar(select(func.count()).select_from(AIUsageLog)
                               .where(AIUsageLog.created_at >= since_30, AIUsageLog.success.is_(False))) or 0
    base.update({
        "scope": "platform",
        "admin": {
            "users_total": db.scalar(select(func.count()).select_from(User).where(User.deleted_at.is_(None))) or 0,
            "users_new_30d": db.scalar(select(func.count()).select_from(User).where(User.created_at >= since_30)) or 0,
            "documents_total": db.scalar(select(func.count()).select_from(Document).where(Document.deleted_at.is_(None))) or 0,
            "active_assignments": active_assignments,
            "unassigned_open_complaints": unassigned,
            "complaints_new_30d": sum(1 for c in complaints if c.created_at and c.created_at >= since_30.replace(tzinfo=c.created_at.tzinfo)),
            "ai_calls_30d": ai_calls_30,
            "ai_failures_30d": ai_failures_30,
        },
        "generated_at": now.isoformat(),
    })
    return base
