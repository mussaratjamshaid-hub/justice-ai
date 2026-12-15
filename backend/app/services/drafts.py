"""AI Legal Document Generator: deterministic, editable template drafts.

Generation is template-based from user-supplied fields plus the user's own
case/complaint data. It deliberately never invents legal provisions,
section numbers or case citations — anything not supplied by the user is
left as a clearly marked [placeholder] for them / their lawyer to complete.
Every draft carries the professional-review notice.
"""
from __future__ import annotations

import io
from datetime import date

NOTICE = "AI-generated draft — for professional review. Not legal advice and not a legal filing."

TEMPLATES = [
    {"id": "complaint_summary", "name": "Complaint summary",
     "description": "A structured one-page summary of your complaint for a lawyer or complaint officer.",
     "fields": ["recipient", "subject", "facts", "requested_action"]},
    {"id": "formal_letter", "name": "Formal letter",
     "description": "A polite formal letter (e.g. to an employer, landlord or service provider) stating facts and a requested action.",
     "fields": ["recipient", "recipient_address", "subject", "facts", "requested_action"]},
    {"id": "application_draft", "name": "Application draft",
     "description": "A formal application draft to an authority or organisation, with placeholders where official details are needed.",
     "fields": ["recipient", "subject", "facts", "requested_action"]},
]


def _v(fields: dict, key: str, placeholder: str) -> str:
    val = (fields.get(key) or "").strip()
    return val if val else f"[{placeholder}]"


def generate_draft(template: str, *, user_name: str, fields: dict, case=None, complaint=None, language: str = "en") -> tuple[str, str]:
    """Return (title, content). Content is plain text the user can edit."""
    today = date.today().strftime("%d %B %Y")
    recipient = _v(fields, "recipient", "Recipient name / designation")
    subject = _v(fields, "subject", "Subject of this document")
    facts = _v(fields, "facts", "Describe what happened, in date order, in your own words")
    action = _v(fields, "requested_action", "State clearly what you are asking for")

    context_lines: list[str] = []
    if complaint is not None:
        context_lines.append(f"Complaint reference: {complaint.reference_no}")
        context_lines.append(f"Complaint title: {complaint.title}")
        if complaint.incident_date:
            context_lines.append(f"Incident date (as recorded): {complaint.incident_date.isoformat()}")
        if complaint.location:
            context_lines.append(f"Location (as recorded): {complaint.location}")
        if complaint.involved_party:
            context_lines.append(f"Other party (as recorded): {complaint.involved_party}")
        if complaint.description:
            context_lines.append(f"Recorded description: {complaint.description}")
    if case is not None:
        context_lines.append(f"Case: {case.title}")
        if case.overview:
            context_lines.append(f"Case overview (AI-organised, unverified): {case.overview}")
        for item in (case.missing_information or [])[:8]:
            context_lines.append(f"Still to confirm: {item}")
    context = "\n".join(context_lines)

    if template == "complaint_summary":
        title = f"Complaint summary — {subject}"
        body = f"""COMPLAINT SUMMARY
{NOTICE}

Date: {today}
Prepared by: {user_name}
Submitted to: {recipient}
Subject: {subject}

1. What happened
{facts}

2. Recorded details
{context or '[No linked complaint or case record — add the reference number, dates and names here.]'}

3. What I am requesting
{action}

4. Documents available
[List the documents you can provide, e.g. agreement, receipts, screenshots, correspondence. Do not attach originals unless asked.]

5. Declaration
The facts above are stated as I understand them. I understand this summary is a preparation aid, that it has not been filed with any court or government body, and that a qualified legal professional should review it before I rely on it.

Signature: ____________________
Name: {user_name}
Date: {today}
"""
    elif template == "formal_letter":
        title = f"Formal letter — {subject}"
        address = _v(fields, "recipient_address", "Recipient address")
        body = f"""{user_name}
[Your address]
[Your phone number]
[Your email]

{today}

To,
{recipient}
{address}

Subject: {subject}

Respected Sir/Madam,

I am writing regarding the matter described below.

{facts}

{context + chr(10) if context else ''}I respectfully request that you {action}.

I would be grateful for a written response within a reasonable time so that this matter can be resolved fairly. I have kept copies of the relevant documents and can provide them on request.

Thank you for your attention to this matter.

Yours faithfully,
{user_name}

---
{NOTICE}
"""
    else:  # application_draft
        title = f"Application — {subject}"
        body = f"""APPLICATION
{NOTICE}

Date: {today}
To: {recipient}
From: {user_name}
Subject: {subject}

Respected Sir/Madam,

With due respect, I submit this application regarding the following matter.

{facts}

{context + chr(10) if context else ''}It is therefore respectfully requested that {action}.

I shall be thankful for your kind consideration. I am ready to provide any further information or documents that may be required, and to have this draft reviewed by a qualified legal professional before submission.

Yours faithfully,
{user_name}
[CNIC / reference number, if required by the receiving office]
[Phone number]

Enclosures: [list attached documents, if any]
"""
    if language == "ur":
        body += "\nنوٹ: یہ مسودہ پیشہ ورانہ جائزے کے لیے ہے۔ یہ قانونی مشورہ نہیں ہے۔\n"
    return title[:200], body


def draft_to_docx(title: str, content: str) -> bytes:
    """Editable DOCX export (python-docx). Notice is the first line."""
    from docx import Document as DocxDocument

    doc = DocxDocument()
    p = doc.add_paragraph()
    run = p.add_run(NOTICE)
    run.bold = True
    run.font.size = doc.styles["Normal"].font.size
    doc.add_heading(title, level=1)
    for block in content.split("\n"):
        if block.strip():
            doc.add_paragraph(block)
        else:
            doc.add_paragraph()
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
