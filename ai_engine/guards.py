"""Post-generation safety guards against fabricated legal references."""
from __future__ import annotations

import re

from .schemas import LegalAnswer

# "Section 21", "s. 9", "Article 10-A", "دفعہ 24", "آرٹیکل 25"
CITATION_RE = re.compile(
    r"\b(?:section|sec\.|s\.|article|art\.|rule|order)\s*\d+[\-\s]?[A-Za-z]?\b|(?:دفعہ|آرٹیکل|شق)\s*\d+",
    re.IGNORECASE,
)

DISCLAIMER_EN = (
    "This is general legal information, not legal advice. Laws and procedures change and depend on your exact "
    "facts and province. Please verify with a qualified lawyer before acting."
)
DISCLAIMER_UR = (
    "یہ عمومی قانونی معلومات ہیں، قانونی مشورہ نہیں۔ قوانین اور طریقہ کار بدلتے رہتے ہیں اور آپ کے حالات و صوبے پر منحصر ہیں۔ "
    "کوئی قدم اٹھانے سے پہلے کسی مستند وکیل سے تصدیق ضرور کریں۔"
)


def disclaimer(lang: str) -> str:
    return DISCLAIMER_UR if lang == "ur" else DISCLAIMER_EN


def _norm(s: str) -> str:
    return re.sub(r"[\s\-\.]+", " ", s.lower()).strip()


def enforce_reference_integrity(answer: LegalAnswer, allowed_chunks: dict[int, str], lang: str = "en") -> tuple[LegalAnswer, dict]:
    """Drop references not in the retrieved set and flag citations that the
    retrieved official text does not contain. Returns (answer, report)."""
    report: dict = {"dropped_references": [], "unverified_citations": []}

    kept = []
    for ref in answer.references:
        if ref.chunk_id in allowed_chunks and ref.chunk_id not in {r.chunk_id for r in kept}:
            kept.append(ref)
        else:
            report["dropped_references"].append(ref.chunk_id)
    answer.references = kept

    corpus = _norm(" ".join(allowed_chunks.values()))
    texts = [answer.summary, *answer.general_information, *answer.possible_rights, *answer.general_procedures, *answer.next_steps]
    seen = set()
    for t in texts:
        for m in CITATION_RE.finditer(t or ""):
            cite = m.group(0)
            if _norm(cite) not in corpus and cite.lower() not in seen:
                seen.add(cite.lower())
                report["unverified_citations"].append(cite)

    if report["dropped_references"]:
        answer.uncertainties.append(
            "Some references suggested by the AI were removed because they were not found in the verified knowledge base."
            if lang != "ur"
            else "کچھ حوالہ جات ہٹا دیے گئے کیونکہ وہ تصدیق شدہ معلوماتی ذخیرے میں موجود نہیں تھے۔"
        )
    if report["unverified_citations"]:
        cites = ", ".join(report["unverified_citations"])
        answer.uncertainties.append(
            f"The following provision numbers could not be matched to verified source text and must be checked with a lawyer: {cites}."
            if lang != "ur"
            else f"درج ذیل دفعات/آرٹیکلز کی تصدیق شدہ متن سے تصدیق نہیں ہو سکی، وکیل سے لازمی تصدیق کریں: {cites}"
        )
    return answer, report
