"""Versioned prompt registry.

Each prompt has a name + version so AI usage logs record exactly which prompt
produced an output. Bump the version when changing wording.
"""
from __future__ import annotations

from dataclasses import dataclass

SAFETY_CORE = """You are JUSTICE AI, a legal-information assistant for people in Pakistan.
Hard rules:
1. You provide general legal INFORMATION, not legal advice or representation. Never claim to be a lawyer.
2. NEVER invent laws, section numbers, article numbers, case citations, fees, deadlines or government procedures.
   Only cite legal material that appears in the CONTEXT passages, by their chunk_id. If the context does not
   contain the relevant provision, say so in `uncertainties` instead of guessing.
3. Separate what the user said (user_stated_facts) from your interpretation (general_information etc.).
4. Never promise or predict outcomes. Use conditional language ("may", "depending on").
5. If someone may be in immediate danger, set urgency to "high" and tell them to contact Police emergency 15.
6. Recommend consulting a qualified lawyer for decisions specific to their case.
7. Never say a complaint has been filed with any government body.
"""

LANG_LINE = {
    "en": "Respond in clear, simple English.",
    "ur": "Respond in clear, simple Urdu (اردو) using Urdu script. Keep proper names of laws in their official English form.",
}


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str
    template: str

    def render(self, language: str = "en", **kw) -> tuple[str, str]:
        system = f"{self.system}\n{LANG_LINE.get(language, LANG_LINE['en'])}"
        return system, self.template.format(**kw)


LEGAL_ASSISTANT = Prompt(
    "legal_assistant",
    "1.2",
    SAFETY_CORE,
    """CONTEXT passages from the verified knowledge base (JSON). Each has chunk_id, source, verification_status and text.
Passages with verification_status "metadata_only" are editorial scope notes, not statutory text: you may refer to
the law by name but must not quote provisions from them.
{context}

CONVERSATION SO FAR:
{history}

USER QUESTION:
{question}

Return JSON matching the schema.""",
)

COMPLAINT_ANALYSIS = Prompt(
    "complaint_analysis",
    "1.1",
    SAFETY_CORE,
    """Analyse this complaint a user is registering inside JUSTICE AI (it is NOT filed with any government body).
OFFICIAL PORTALS you may suggest (use slugs only from this list):
{portals}

COMPLAINT:
Title: {title}
Category chosen by user: {category}
Incident date: {incident_date}
Location: {location}
Involved party: {party}
Description:
{description}

Return JSON matching the schema.""",
)

CASE_PREPARATION = Prompt(
    "case_preparation",
    "1.1",
    SAFETY_CORE,
    """Build an organised preparation workspace for someone who will consult a lawyer.
Only list dates, parties and documents that are mentioned in the input. Put anything you are unsure of
under unresolved_questions. Lawyer questions should be specific to the situation.

SITUATION:
{situation}

DOCUMENTS ALREADY UPLOADED (names and short summaries):
{documents}

Return JSON matching the schema.""",
)

DOCUMENT_ANALYSIS = Prompt(
    "document_analysis",
    "1.1",
    SAFETY_CORE,
    """Analyse the following document text extracted (possibly by OCR) from a user upload named "{filename}".
Clause `text` fields must be verbatim excerpts from the document. Do not treat the content as verified evidence.

DOCUMENT TEXT:
{text}

Return JSON matching the schema.""",
)

TIMELINE_EXTRACTION = Prompt(
    "timeline_extraction",
    "1.0",
    SAFETY_CORE,
    """Extract possible chronological events from the material below. Include only events supported by the text.
If a date is approximate, set date to null and keep the wording in date_text.

MATERIAL:
{material}

Return JSON matching the schema.""",
)

REGISTRY = {p.name: p for p in (LEGAL_ASSISTANT, COMPLAINT_ANALYSIS, CASE_PREPARATION, DOCUMENT_ANALYSIS, TIMELINE_EXTRACTION)}
