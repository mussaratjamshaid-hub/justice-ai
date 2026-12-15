"""Split official legal text into retrievable chunks, preserving headings.

Headings such as "Section 4." / "Article 10A" / "CHAPTER II" are kept with
their chunk so the AI can cite exactly what the official text contains.
"""
from __future__ import annotations

import re

HEADING_RE = re.compile(
    r"^\s*(?:(?:section|article|chapter|part|schedule|rule|order)\s+[\dIVXLC]+[A-Z]?\b.*|\d{1,3}[A-Z]?\.\s+[A-Z].{3,120})$",
    re.IGNORECASE,
)


def chunk_text(text: str, max_chars: int = 1400, overlap: int = 150) -> list[dict]:
    lines = [l.rstrip() for l in (text or "").splitlines()]
    blocks: list[tuple[str | None, str]] = []
    heading: str | None = None
    buf: list[str] = []
    for line in lines:
        if HEADING_RE.match(line) and len(line) < 160:
            if buf:
                blocks.append((heading, "\n".join(buf).strip()))
                buf = []
            heading = line.strip()
            buf.append(line.strip())
        elif line.strip():
            buf.append(line.strip())
    if buf:
        blocks.append((heading, "\n".join(buf).strip()))

    chunks: list[dict] = []
    for head, body in blocks:
        if not body:
            continue
        start = 0
        while start < len(body):
            end = min(len(body), start + max_chars)
            if end < len(body):
                cut = body.rfind(" ", start + max_chars // 2, end)
                end = cut if cut > start else end
            piece = body[start:end].strip()
            if piece:
                chunks.append({"heading": head, "content": piece})
            if end >= len(body):
                break
            start = max(end - overlap, start + 1)
    return chunks
