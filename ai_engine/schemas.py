"""Structured output contracts shared by live (Gemini) and demo engines.

These Pydantic models are passed to Gemini as `response_schema`, so the model
must return JSON matching them; the backend re-validates every response.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

TOPICS = [
    "family",
    "property",
    "employment",
    "consumer",
    "cybercrime",
    "tenancy",
    "harassment",
    "financial",
    "civil",
]

COMPLAINT_CATEGORIES = [
    "workplace",
    "consumer",
    "property",
    "family",
    "cybercrime",
    "harassment",
    "financial",
    "other",
]


class Reference(BaseModel):
    chunk_id: int = Field(description="ID of a retrieved knowledge-base passage. MUST be one of the provided IDs.")
    relevance: str = Field(description="One sentence on why this passage is relevant.")


class LegalAnswer(BaseModel):
    topic: str = Field(description=f"One of: {', '.join(TOPICS)}")
    summary: str = Field(description="2-4 sentence plain-language overview.")
    user_stated_facts: list[str] = Field(description="Facts exactly as the user stated them. No inference.")
    general_information: list[str] = Field(description="General legal information relevant to the topic (AI interpretation).")
    possible_rights: list[str] = Field(description="Rights that MAY be relevant, phrased conditionally.")
    general_procedures: list[str] = Field(description="General procedural options. No guaranteed outcomes.")
    references: list[Reference] = Field(description="Only passages from the provided context. Empty list if none apply.")
    uncertainties: list[str] = Field(description="What is unclear, jurisdiction-dependent or needs a lawyer to confirm.")
    follow_up_questions: list[str] = Field(description="Questions that would clarify the situation.")
    next_steps: list[str] = Field(description="Practical, safe next steps.")
    consult_professional: bool = Field(description="True when a qualified lawyer should review the matter.")
    urgency: str = Field(description="low | medium | high. high if safety risk or an imminent deadline is mentioned.")


class ComplaintAnalysis(BaseModel):
    suggested_category: str = Field(description=f"One of: {', '.join(COMPLAINT_CATEGORIES)}")
    summary: str = Field(description="Neutral 2-3 sentence summary of the complaint.")
    key_facts: list[str]
    missing_details: list[str] = Field(description="Information that would strengthen the complaint.")
    next_steps: list[str] = Field(description="Recommended next steps for seeking appropriate assistance.")
    suggested_portal_slugs: list[str] = Field(description="Slugs from the provided official portal list only.")


class DatedItem(BaseModel):
    date: str = Field(description="ISO date YYYY-MM-DD if known, else the phrase used by the user")
    description: str


class Party(BaseModel):
    name: str
    role: str


class CasePreparation(BaseModel):
    overview: str
    main_issues: list[str]
    important_dates: list[DatedItem]
    parties: list[Party]
    available_documents: list[str]
    missing_information: list[str]
    lawyer_questions: list[str]
    preparation_steps: list[str]
    unresolved_questions: list[str]


class Clause(BaseModel):
    title: str
    text: str = Field(description="Verbatim excerpt from the document (max ~300 chars).")
    explanation: str = Field(description="Plain-language explanation.")


class DocumentAnalysis(BaseModel):
    document_type: str
    summary: str
    plain_language_explanation: str
    key_dates: list[DatedItem]
    names: list[str]
    important_clauses: list[Clause]
    missing_information: list[str]
    cautions: list[str]


class TimelineItem(BaseModel):
    title: str
    date: str | None = Field(description="YYYY-MM-DD when determinable, otherwise null")
    date_text: str | None = Field(description="Original date wording from the source")
    description: str
    category: str = Field(description="incident | communication | payment | legal | document | meeting | general")


class TimelineExtraction(BaseModel):
    events: list[TimelineItem]
