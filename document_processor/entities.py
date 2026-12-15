"""Deterministic information extraction (dates, names, amounts, clauses).

Used directly in demo mode and as a cross-check for AI output in live mode.
Everything returned here is a *candidate*, never verified evidence.
"""
from __future__ import annotations

import re
from datetime import date

MONTHS = {
    m: i
    for i, names in enumerate(
        [
            ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",), ("jun", "june"),
            ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
            ("dec", "december"),
        ],
        start=1,
    )
    for m in names
}
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b"), "dmy"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MON},?\s+(\d{{4}})\b", re.I), "d_mon_y"),
    (re.compile(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I), "mon_d_y"),
    (re.compile(rf"\b{_MON}\s+(\d{{4}})\b", re.I), "mon_y"),
]


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        if 1900 <= y <= 2100:
            return date(y, m, d)
    except ValueError:
        return None
    return None


def find_dates(text: str) -> list[dict]:
    """Returns [{"text", "iso" (or None), "start", "end"}], de-duplicated, in order of appearance."""
    found: list[dict] = []
    taken: list[tuple[int, int]] = []
    for rx, kind in DATE_PATTERNS:
        for m in rx.finditer(text or ""):
            if any(not (m.end() <= s or m.start() >= e) for s, e in taken):
                continue
            g = m.groups()
            iso = None
            if kind == "ymd":
                iso = _safe_date(int(g[0]), int(g[1]), int(g[2]))
            elif kind == "dmy":  # Pakistan uses day/month/year
                iso = _safe_date(int(g[2]), int(g[1]), int(g[0]))
            elif kind == "d_mon_y":
                iso = _safe_date(int(g[2]), MONTHS[g[1].lower()[:3] if g[1].lower()[:4] != "sept" else "sep"], int(g[0]))
            elif kind == "mon_d_y":
                iso = _safe_date(int(g[2]), MONTHS[g[0].lower()[:3]], int(g[1]))
            elif kind == "mon_y":
                iso = None  # month precision only – keep as text
            taken.append((m.start(), m.end()))
            found.append({"text": m.group(0), "iso": iso.isoformat() if iso else None, "start": m.start(), "end": m.end()})
    return sorted(found, key=lambda x: x["start"])


NAME_RE = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof|Mian|Syed|Chaudhry|Ch|Malik|Rana|Sheikh|Advocate)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})")
ORG_RE = re.compile(r"\b([A-Z][\w&]*(?:\s+[A-Z][\w&]*){0,4}\s+(?:Ltd|Limited|Pvt|Private|Company|Corporation|Bank|Traders|Enterprises|Authority|Department|Council|School|Hospital|University)\.?)")
AMOUNT_RE = re.compile(r"\b(?:Rs\.?|PKR|روپے)\s?[\d,]+(?:\.\d+)?(?:\s?(?:lakh|lac|crore|million))?|\b[\d,]{3,}\s?(?:rupees|روپے)\b", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+92|0)3\d{2}[\s-]?\d{7}\b")


def find_names(text: str) -> list[str]:
    names = [m.group(0).strip() for m in NAME_RE.finditer(text or "")]
    orgs = [m.group(1).strip() for m in ORG_RE.finditer(text or "")]
    out: list[str] = []
    for n in names + orgs:
        if n not in out:
            out.append(n)
    return out[:25]


def find_amounts(text: str) -> list[str]:
    return list(dict.fromkeys(m.group(0).strip() for m in AMOUNT_RE.finditer(text or "")))[:20]


CLAUSE_KEYWORDS = {
    "Termination": ["terminat", "dismiss", "notice period", "برطرف"],
    "Payment": ["payment", "salary", "wage", "rent", "installment", "instalment", "fee", "ادائیگی", "تنخواہ", "کرایہ"],
    "Security deposit / advance": ["security deposit", "advance", "deposit"],
    "Penalty / damages": ["penalty", "damages", "compensation", "fine", "liquidated"],
    "Duration / term": ["period of", "term of", "valid until", "expire", "duration", "months from"],
    "Dispute resolution": ["arbitration", "dispute", "jurisdiction", "court"],
    "Confidentiality": ["confidential", "non-disclosure"],
    "Warranty / guarantee": ["warranty", "guarantee", "replace", "refund"],
    "Obligations": ["shall", "must", "undertake", "agree to", "responsible for"],
}


_ABBREV = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|Prof|Rs|No|Ltd|Pvt|Co|St|Ch|vs|i\.e|e\.g|Sr|Jr)\.|\b[A-Z]\.)$")


def split_sentences(text: str) -> list[str]:
    raw = re.split(r"(?<=[.!?۔])\s+|\n{2,}", text or "")
    merged: list[str] = []
    for p in raw:
        if merged and _ABBREV.search(merged[-1]):
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return [re.sub(r"\s+", " ", p).strip() for p in merged if len(p.strip()) > 3]


def find_clauses(text: str, limit: int = 8) -> list[dict]:
    out: list[dict] = []
    seen_titles: dict[str, int] = {}
    for s in split_sentences(text):
        low = s.lower()
        for title, kws in CLAUSE_KEYWORDS.items():
            if any(k in low for k in kws):
                if seen_titles.get(title, 0) >= 2:
                    continue
                seen_titles[title] = seen_titles.get(title, 0) + 1
                out.append({"title": title, "text": s[:300]})
                break
        if len(out) >= limit:
            break
    return out


def guess_document_type(text: str, filename: str = "") -> str:
    low = (text[:4000] + " " + filename).lower()
    table = [
        ("Tenancy / rent agreement", ["tenancy", "rent agreement", "lease", "landlord", "tenant", "کرایہ نامہ"]),
        ("Employment contract / letter", ["employment", "appointment letter", "employee", "salary", "termination letter"]),
        ("Receipt / invoice", ["invoice", "receipt", "bill no", "total amount"]),
        ("Legal notice", ["legal notice", "notice under", "through counsel"]),
        ("Nikah nama / family document", ["nikah", "نکاح", "marriage"]),
        ("Property document", ["sale deed", "registry", "fard", "mutation", "plot no", "انتقال"]),
        ("Bank / financial statement", ["account statement", "cheque", "bank", "transaction"]),
        ("Screenshot / message record", ["whatsapp", "message", "sent at", "facebook"]),
        ("Agreement / contract", ["agreement", "contract", "parties", "hereinafter"]),
    ]
    for label, kws in table:
        if any(k in low for k in kws):
            return label
    return "General document"
