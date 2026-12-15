from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(
    db: Session,
    actor_id: int | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | str | None = None,
    *,
    sensitive: bool = False,
    meta: dict | None = None,
    details: dict | None = None,
    commit: bool = False,
) -> AuditLog:
    meta = meta or {}
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        sensitive=sensitive,
        ip=meta.get("ip"),
        user_agent=meta.get("user_agent"),
        details=details,
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry
