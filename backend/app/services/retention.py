"""Data-retention policy: purge abandoned drafts, old AI conversations and usage logs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AIConversation, AIUsageLog, Complaint, Document
from app.services.audit import audit
from app.services.storage import delete_file


def apply_retention(db: Session, actor_id: int | None = None) -> dict:
    s = get_settings()
    now = datetime.now(timezone.utc)
    out = {"drafts": 0, "conversations": 0, "usage_logs": 0}
    if s.RETENTION_DRAFT_DAYS > 0:
        cutoff = now - timedelta(days=s.RETENTION_DRAFT_DAYS)
        for c in db.scalars(select(Complaint).where(Complaint.status == "draft", Complaint.updated_at < cutoff)).all():
            for d in db.scalars(select(Document).where(Document.complaint_id == c.id)).all():
                delete_file(d.stored_filename)
                db.delete(d)
            db.delete(c)
            out["drafts"] += 1
    if s.RETENTION_CONVERSATION_DAYS > 0:
        cutoff = now - timedelta(days=s.RETENTION_CONVERSATION_DAYS)
        for cv in db.scalars(select(AIConversation).where(AIConversation.updated_at < cutoff)).all():
            db.delete(cv)
            out["conversations"] += 1
    if s.RETENTION_AI_USAGE_LOG_DAYS > 0:
        cutoff = now - timedelta(days=s.RETENTION_AI_USAGE_LOG_DAYS)
        out["usage_logs"] = db.execute(delete(AIUsageLog).where(AIUsageLog.created_at < cutoff)).rowcount or 0
    audit(db, actor_id, "privacy.retention_run", details=out)
    db.commit()
    return out
