"""Text extraction with OCR fallback for scanned PDFs and images."""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass

log = logging.getLogger("justice_ai.extract")
MAX_CHARS = 200_000


@dataclass
class Extraction:
    text: str
    ocr_used: bool
    page_count: int | None
    warnings: list[str]


def _ocr_image(img, langs: str) -> str:
    try:
        import pytesseract

        available = set(pytesseract.get_languages(config=""))
        wanted = [l for l in langs.split("+") if l in available] or ["eng"]
        return pytesseract.image_to_string(img, lang="+".join(wanted))
    except Exception as exc:  # tesseract missing or failed
        log.warning("OCR failed: %s", exc)
        raise


def extract_pdf(data: bytes, langs: str) -> Extraction:
    import pymupdf as fitz
    from PIL import Image

    warnings: list[str] = []
    ocr_used = False
    parts: list[str] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for i, page in enumerate(doc):
            txt = page.get_text("text") or ""
            if len(txt.strip()) < 25 and i < 30:  # likely scanned page
                try:
                    pix = page.get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    txt = _ocr_image(img, langs)
                    ocr_used = True
                except Exception:
                    warnings.append(f"OCR unavailable for page {i + 1}")
            parts.append(txt)
        pages = doc.page_count
    return Extraction("\n\n".join(parts)[:MAX_CHARS], ocr_used, pages, warnings)


def extract_docx(data: bytes) -> Extraction:
    import docx

    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return Extraction("\n".join(parts)[:MAX_CHARS], False, None, [])


def extract_txt(data: bytes) -> Extraction:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return Extraction(text[:MAX_CHARS], False, None, [])


def extract_image(data: bytes, langs: str) -> Extraction:
    from PIL import Image

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return Extraction(_ocr_image(img, langs)[:MAX_CHARS], True, 1, [])
    except Exception:
        return Extraction("", False, 1, ["OCR engine unavailable – image stored without extracted text"])


def extract_text(data: bytes, extension: str, langs: str = "eng+urd") -> Extraction:
    ext = extension.lower()
    try:
        if ext == ".pdf":
            return extract_pdf(data, langs)
        if ext == ".docx":
            return extract_docx(data)
        if ext == ".txt":
            return extract_txt(data)
        if ext in (".jpg", ".jpeg", ".png"):
            return extract_image(data, langs)
    except Exception as exc:
        log.warning("extraction failed for %s: %s", ext, exc)
        return Extraction("", False, None, [f"Text extraction failed: {type(exc).__name__}"])
    return Extraction("", False, None, ["Unsupported type"])
