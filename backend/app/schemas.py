"""API request/response models (input validation lives here)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength

Lang = Literal["en", "ur"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    role: Literal["citizen", "legal_professional"] = "citizen"
    preferred_language: Lang = "en"
    accept_terms: bool

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        validate_password_strength(v)
        return v

    @field_validator("accept_terms")
    @classmethod
    def must_accept(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must accept the terms and privacy notice")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResetIn(TokenIn):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class ProfileOut(ORM):
    phone: str | None = None
    city: str | None = None
    province: str | None = None
    organization: str | None = None
    bio: str | None = None
    bar_enrollment_no: str | None = None
    bar_council: str | None = None
    specializations: list[str] = []
    professional_status: str = "none"
    notify_email: bool = True
    ai_processing_consent: bool = False


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: str
    email_verified: bool
    preferred_language: str
    is_active: bool
    is_demo: bool
    created_at: datetime
    profile: ProfileOut | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=160)
    preferred_language: Lang | None = None
    phone: str | None = Field(None, max_length=30, pattern=r"^[+\d\s\-()]*$")
    city: str | None = Field(None, max_length=80)
    province: str | None = Field(None, max_length=80)
    organization: str | None = Field(None, max_length=160)
    bio: str | None = Field(None, max_length=2000)
    notify_email: bool | None = None
    ai_processing_consent: bool | None = None


class ProfessionalVerificationIn(BaseModel):
    bar_council: str = Field(min_length=3, max_length=120)
    bar_enrollment_no: str = Field(min_length=2, max_length=80)
    specializations: list[str] = Field(default_factory=list, max_length=10)


# ---------------------------------------------------------------- complaints
class ComplaintIn(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    category: str | None = Field(None, max_length=40)
    description: str = Field("", max_length=20000)
    incident_date: date | None = None
    location: str | None = Field(None, max_length=200)
    involved_party: str | None = Field(None, max_length=200)
    preferred_language: Lang = "en"
    consent_given: bool = False

    @field_validator("incident_date")
    @classmethod
    def not_future(cls, v: date | None) -> date | None:
        if v and v > date.today():
            raise ValueError("Incident date cannot be in the future")
        return v


class ComplaintUpdate(BaseModel):
    title: str | None = Field(None, min_length=5, max_length=200)
    category: str | None = Field(None, max_length=40)
    description: str | None = Field(None, max_length=20000)
    incident_date: date | None = None
    location: str | None = Field(None, max_length=200)
    involved_party: str | None = Field(None, max_length=200)
    preferred_language: Lang | None = None
    consent_given: bool | None = None


class StatusChangeIn(BaseModel):
    status: str
    note: str | None = Field(None, max_length=4000)


class ResponseIn(BaseModel):
    note: str = Field(min_length=3, max_length=4000)


# ---------------------------------------------------------------- AI assistant
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=6000)
    conversation_id: int | None = None
    language: Lang = "en"


# ---------------------------------------------------------------- cases
class CaseIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    situation: str = Field(min_length=20, max_length=30000)
    category: str | None = Field(None, max_length=40)
    complaint_id: int | None = None
    consent_given: bool
    generate: bool = True
    language: Lang = "en"


class CaseUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=200)
    category: str | None = None
    situation: str | None = Field(None, max_length=30000)
    status: Literal["active", "archived"] | None = None
    overview: str | None = Field(None, max_length=10000)
    main_issues: list[str] | None = None
    important_dates: list[dict] | None = None
    parties: list[dict] | None = None
    available_documents: list[str] | None = None
    missing_information: list[str] | None = None
    lawyer_questions: list[str] | None = None
    preparation_steps: list[str] | None = None
    unresolved_questions: list[str] | None = None


class TimelineIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    event_date: date | None = None
    date_text: str | None = Field(None, max_length=80)
    description: str = Field("", max_length=5000)
    category: Literal["incident", "communication", "payment", "legal", "document", "meeting", "general"] = "general"
    document_id: int | None = None
    verification_status: Literal["unverified", "user_confirmed", "document_supported"] = "user_confirmed"


class TimelineUpdate(BaseModel):
    title: str | None = Field(None, min_length=2, max_length=200)
    event_date: date | None = None
    date_text: str | None = None
    description: str | None = Field(None, max_length=5000)
    category: Literal["incident", "communication", "payment", "legal", "document", "meeting", "general"] | None = None
    document_id: int | None = None
    verification_status: Literal["unverified", "user_confirmed", "document_supported"] | None = None


class EvidenceIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field("", max_length=5000)
    category: Literal["document", "photo", "screenshot", "receipt", "correspondence", "witness", "audio_video", "other"] = "document"
    private_notes: str | None = Field(None, max_length=5000)
    document_id: int | None = None
    event_ids: list[int] = Field(default_factory=list)


class EvidenceUpdate(BaseModel):
    title: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=5000)
    category: Literal["document", "photo", "screenshot", "receipt", "correspondence", "witness", "audio_video", "other"] | None = None
    private_notes: str | None = Field(None, max_length=5000)
    document_id: int | None = None
    event_ids: list[int] | None = None


class GrantIn(BaseModel):
    professional_id: int
    include_documents: bool = False


# ---------------------------------------------------------------- consultations
class ConsultationIn(BaseModel):
    topic: str = Field(min_length=3, max_length=200)
    message: str = Field("", max_length=5000)
    case_id: int | None = None
    professional_id: int | None = None
    preferred_mode: Literal["online", "in_person", "phone"] = "online"
    share_case: bool = False
    share_documents: bool = False


class ConsultationAction(BaseModel):
    action: Literal["accept", "decline", "schedule", "complete", "cancel"]
    scheduled_at: datetime | None = None
    note: str | None = Field(None, max_length=2000)


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    shared_with_client: bool = False


# ---------------------------------------------------------------- admin
class AssignIn(BaseModel):
    officer_id: int


class SensitiveAccessIn(BaseModel):
    reason: str = Field(min_length=15, max_length=1000)


class UserAdminUpdate(BaseModel):
    role: Literal["citizen", "legal_professional", "complaint_officer", "administrator"] | None = None
    is_active: bool | None = None


class ProfessionalDecisionIn(BaseModel):
    decision: Literal["verified", "rejected"]
    note: str | None = Field(None, max_length=1000)


class CreateStaffIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    role: Literal["complaint_officer", "administrator"]
    temporary_password: str

    @field_validator("temporary_password")
    @classmethod
    def strong(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class LegalSourceIn(BaseModel):
    slug: str = Field(min_length=3, max_length=80, pattern=r"^[a-z0-9\-]+$")
    title: str = Field(min_length=3, max_length=255)
    jurisdiction: str = Field("Federal", max_length=60)
    source_type: Literal["statute", "ordinance", "rules", "official_guidance"] = "statute"
    categories: list[str] = Field(default_factory=list)
    year: int | None = Field(None, ge=1800, le=2100)
    official_url: str | None = Field(None, max_length=500, pattern=r"^https://")
    publisher: str | None = Field(None, max_length=160)
    publication_date: date | None = None
    verification_status: Literal["verified_text", "metadata_only", "unverified"] = "unverified"
    notes: str | None = Field(None, max_length=4000)
    text: str | None = Field(None, max_length=2_000_000, description="Official text to chunk and index")


class LegalSourceUpdate(BaseModel):
    title: str | None = None
    official_url: str | None = Field(None, max_length=500, pattern=r"^https://")
    verification_status: Literal["verified_text", "metadata_only", "unverified"] | None = None
    notes: str | None = None
    is_active: bool | None = None
    categories: list[str] | None = None


class PortalIn(BaseModel):
    slug: str = Field(min_length=3, max_length=80, pattern=r"^[a-z0-9\-]+$")
    name: str = Field(min_length=3, max_length=200)
    name_ur: str | None = None
    categories: list[str] = Field(default_factory=list)
    jurisdiction: str = "Federal"
    website: str = Field(pattern=r"^https?://", max_length=300)
    complaint_url: str | None = Field(None, pattern=r"^https?://", max_length=300)
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    eligibility: str = ""
    guidance: list[str] = Field(default_factory=list)
    notes: str | None = None
    verification_status: Literal["verified", "pending"] = "pending"
    verification_source: str | None = None
    last_verified_at: date | None = None
    is_active: bool = True


# ---------------------------------------------------------------- drafts & notification preferences (upgrade)
class DraftGenerateIn(BaseModel):
    template: Literal["complaint_summary", "formal_letter", "application_draft"]
    title: str | None = Field(None, max_length=200)
    case_id: int | None = None
    complaint_id: int | None = None
    language: Lang = "en"
    # Free-form, user-supplied fields (recipient, subject, facts, requested_action, ...)
    fields: dict[str, str] = Field(default_factory=dict)


class DraftUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    content: str | None = Field(None, max_length=60000)


class NotificationPrefsIn(BaseModel):
    complaint_updates: bool | None = None
    consultation_reminders: bool | None = None
    pending_tasks: bool | None = None


TokenOut.model_rebuild()
