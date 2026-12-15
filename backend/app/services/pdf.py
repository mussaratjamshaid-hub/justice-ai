"""Print-friendly PDF reports (ReportLab) with Urdu shaping support."""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#0B1426")
TEAL = colors.HexColor("#0E9F8E")
GOLD = colors.HexColor("#C9A54C")
GREY = colors.HexColor("#5B6475")

_ARABIC = re.compile(r"[؀-ۿ]")
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
for cand in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
    if Path(cand).exists():
        pdfmetrics.registerFont(TTFont("DejaVu", cand))
        bold = cand.replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", bold if Path(bold).exists() else cand))
        FONT, FONT_BOLD = "DejaVu", "DejaVu-Bold"
        break


def shape(text: str) -> str:
    """Shape Arabic-script (Urdu) text for correct glyph joining and RTL order."""
    text = "" if text is None else str(text)
    if not _ARABIC.search(text):
        return escape(text)
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return escape(get_display(arabic_reshaper.reshape(text)))
    except Exception:
        return escape(text)


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontName=FONT_BOLD, textColor=NAVY, fontSize=20, leading=24, alignment=0),
        "sub": ParagraphStyle("s", parent=ss["Normal"], fontName=FONT, textColor=GREY, fontSize=9.5, leading=13),
        "h": ParagraphStyle("h", parent=ss["Heading2"], fontName=FONT_BOLD, textColor=TEAL, fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=4),
        "p": ParagraphStyle("p", parent=ss["Normal"], fontName=FONT, fontSize=10, leading=14),
        "p_rtl": ParagraphStyle("pr", parent=ss["Normal"], fontName=FONT, fontSize=10.5, leading=16, alignment=TA_RIGHT),
        "small": ParagraphStyle("sm", parent=ss["Normal"], fontName=FONT, fontSize=8, leading=11, textColor=GREY),
        "disc": ParagraphStyle("d", parent=ss["Normal"], fontName=FONT, fontSize=8.5, leading=12, textColor=NAVY,
                               backColor=colors.HexColor("#F6F1E3"), borderColor=GOLD, borderWidth=0.6, borderPadding=6),
    }


def _para(text: str, st) -> Paragraph:
    style = st["p_rtl"] if _ARABIC.search(str(text or "")) else st["p"]
    return Paragraph(shape(text), style)


DEFAULT_DISCLAIMER = (
    "IMPORTANT: This document was prepared with JUSTICE AI from information supplied by the user and AI-generated "
    "organisation. It is NOT a legal filing, NOT a professional legal opinion and has NOT been submitted to any court or "
    "government body. AI-extracted information is unverified. References marked as requiring verification must be "
    "checked against official sources by a qualified lawyer."
)


def build_pdf(title: str, subtitle: str, sections: list[dict], *, disclaimer: str = DEFAULT_DISCLAIMER, footer_ref: str = "") -> bytes:
    """sections: [{"heading": str, "paragraphs": [str], "bullets": [str], "table": {"header": [...], "rows": [[...]]}}]"""
    buf = io.BytesIO()
    st = _styles()
    generated = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, A4[1] - 14 * mm, A4[0], 14 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont(FONT_BOLD, 11)
        canvas.drawString(18 * mm, A4[1] - 9 * mm, "JUSTICE AI")
        canvas.setFillColor(GOLD)
        canvas.setFont(FONT, 8)
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 9 * mm, "Understand Your Rights · Organize Your Case · Prepare for Justice")
        canvas.setFillColor(GREY)
        canvas.setFont(FONT, 7.5)
        canvas.drawString(18 * mm, 10 * mm, f"Generated {generated} {('· ' + footer_ref) if footer_ref else ''} · Not a legal filing")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=22 * mm, bottomMargin=18 * mm,
                            title=title, author="JUSTICE AI")
    story = [Paragraph(shape(title), st["title"]), Paragraph(shape(subtitle), st["sub"]), Spacer(1, 6), Paragraph(escape(disclaimer), st["disc"]), Spacer(1, 6)]
    for sec in sections:
        story.append(Paragraph(shape(sec["heading"]), st["h"]))
        for p in sec.get("paragraphs", []) or []:
            if p:
                story.append(_para(p, st))
                story.append(Spacer(1, 3))
        bullets = [b for b in (sec.get("bullets") or []) if b]
        if bullets:
            story.append(ListFlowable([ListItem(_para(b, st), leftIndent=10) for b in bullets], bulletType="bullet", start="•", leftIndent=12))
        elif "bullets" in sec and not sec.get("paragraphs") and not sec.get("table"):
            story.append(Paragraph("— None recorded —", st["small"]))
        tbl = sec.get("table")
        if tbl and tbl.get("rows"):
            data = [[Paragraph(shape(h), ParagraphStyle("th", parent=st["p"], fontName=FONT_BOLD, textColor=colors.white, fontSize=9)) for h in tbl["header"]]]
            for r in tbl["rows"]:
                data.append([Paragraph(shape(c), ParagraphStyle("td", parent=st["p"], fontSize=8.5, leading=11)) for c in r])
            t = Table(data, repeatRows=1, colWidths=tbl.get("widths"))
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F9")]),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD2DC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(t)
        elif tbl is not None:
            story.append(Paragraph("— None recorded —", st["small"]))
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()
