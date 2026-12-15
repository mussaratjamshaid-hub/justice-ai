"""Central object-level authorization.

Rules (summarised in README → Security model):
* Citizens: only their own complaints, cases, documents and evidence.
* Complaint officers: only complaints with an *active* assignment to them, and
  documents attached to those complaints.
* Legal professionals: only cases the owner explicitly shared with them
  (CaseAccessGrant). Documents only if the grant includes documents.
  Must hold verified professional status.
* Administrators: metadata for management, never private narratives or files by
  default. Full complaint text requires a logged "sensitive access" request.

Unauthorized lookups raise 404 so object IDs cannot be probed.
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ROLE_OFFICER,
    ROLE_PROFESSIONAL,
    CaseAccessGrant,
    CaseRecord,
    Complaint,
    ComplaintAssignment,
    Document,
    User,
)


def not_found(what: str = "Resource") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


def officer_assigned(db: Session, officer_id: int, complaint_id: int) -> bool:
    return (
        db.scalar(
            select(ComplaintAssignment.id).where(
                ComplaintAssignment.complaint_id == complaint_id,
                ComplaintAssignment.officer_id == officer_id,
                ComplaintAssignment.active.is_(True),
            )
        )
        is not None
    )


def is_verified_professional(user: User) -> bool:
    return user.role_name == ROLE_PROFESSIONAL and user.profile is not None and user.profile.professional_status == "verified"


def active_grant(db: Session, case_id: int, user_id: int) -> CaseAccessGrant | None:
    return db.scalar(
        select(CaseAccessGrant).where(
            CaseAccessGrant.case_id == case_id,
            CaseAccessGrant.grantee_id == user_id,
            CaseAccessGrant.revoked_at.is_(None),
        )
    )


def get_complaint_for(db: Session, user: User, complaint_id: int, *, write: bool = False) -> Complaint:
    c = db.get(Complaint, complaint_id)
    if not c:
        raise not_found("Complaint")
    if c.user_id == user.id:
        return c
    if not write and user.role_name == ROLE_OFFICER and officer_assigned(db, user.id, c.id):
        return c
    raise not_found("Complaint")


def get_case_for(db: Session, user: User, case_id: int, *, write: bool = False) -> CaseRecord:
    case = db.get(CaseRecord, case_id)
    if not case:
        raise not_found("Case")
    if case.user_id == user.id:
        return case
    if not write and is_verified_professional(user) and active_grant(db, case.id, user.id):
        return case
    raise not_found("Case")


def get_document_for(db: Session, user: User, doc_id: int, *, write: bool = False) -> Document:
    d = db.get(Document, doc_id)
    if not d or d.deleted_at is not None:
        raise not_found("Document")
    if d.owner_id == user.id:
        return d
    if write:
        raise not_found("Document")
    if user.role_name == ROLE_OFFICER and d.complaint_id and officer_assigned(db, user.id, d.complaint_id):
        return d
    if d.case_id and is_verified_professional(user):
        g = active_grant(db, d.case_id, user.id)
        if g and g.include_documents:
            return d
    raise not_found("Document")
