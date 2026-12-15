"""Upload validation: extension whitelist, magic-byte sniffing, size limits."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


class UploadRejected(ValueError):
    pass


@dataclass
class ValidatedFile:
    safe_name: str
    extension: str
    mime_type: str


def sanitize_filename(name: str) -> str:
    name = (name or "file").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w.\- ()؀-ۿ]", "_", name).strip(" .") or "file"
    return name[:200]


def sniff(data: bytes, ext: str) -> bool:
    if ext == ".pdf":
        return data[:5] == b"%PDF-"
    if ext == ".png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ext in (".jpg", ".jpeg"):
        return data[:3] == b"\xff\xd8\xff"
    if ext == ".docx":
        if data[:2] != b"PK":
            return False
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
                if "word/document.xml" not in names:
                    return False
                # reject macro-enabled / embedded binaries
                return not any(n.endswith("vbaProject.bin") for n in names)
        except zipfile.BadZipFile:
            return False
    if ext == ".txt":
        if b"\x00" in data[:4096]:
            return False
        try:
            data[:65536].decode("utf-8")
            return True
        except UnicodeDecodeError:
            try:
                data[:65536].decode("cp1252")
                return True
            except UnicodeDecodeError:
                return False
    return False


def validate_upload(filename: str, data: bytes, max_bytes: int) -> ValidatedFile:
    safe = sanitize_filename(filename)
    ext = ("." + safe.rsplit(".", 1)[-1].lower()) if "." in safe else ""
    if ext not in ALLOWED:
        raise UploadRejected(f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED))}")
    if not data:
        raise UploadRejected("The file is empty")
    if len(data) > max_bytes:
        raise UploadRejected(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
    if not sniff(data, ext):
        raise UploadRejected("File content does not match its extension")
    return ValidatedFile(safe, ext, ALLOWED[ext])
