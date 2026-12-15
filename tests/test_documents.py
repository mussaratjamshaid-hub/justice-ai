import io

import pymupdf as fitz
from docx import Document as Docx
from PIL import Image, ImageDraw


def _pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    return doc.tobytes()


def _docx(text: str) -> bytes:
    d = Docx()
    for line in text.split("\n"):
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _png_with_text(text: str) -> bytes:
    img = Image.new("RGB", (900, 120), "white")
    ImageDraw.Draw(img).text((10, 40), text, fill="black", font_size=36)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


AGREEMENT = ("TENANCY AGREEMENT\nThis agreement is made on 1 January 2026 between Mr. Kashif Raza (landlord) and Ms. Hina Aslam (tenant).\n"
             "The monthly rent shall be Rs. 45,000 payable by the 5th of each month.\nA security deposit of Rs. 90,000 shall be refunded on vacating.\n"
             "Either party may terminate this agreement with two months notice.")


def test_upload_pdf_extract_and_analyze(client, citizen):
    h, _ = citizen
    r = client.post("/api/documents", data={"analyze": "true", "category": "contract"},
                    files={"file": ("agreement.pdf", _pdf("Tenancy agreement dated 1 January 2026. Monthly rent shall be Rs. 45,000. Mr. Kashif Raza is landlord."), "application/pdf")}, headers=h)
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["has_text"] and d["page_count"] == 1 and len(d["sha256"]) == 64
    a = d["analysis"]
    assert a["document_type"].startswith("Tenancy")
    assert any(x["date"] == "2026-01-01" for x in a["key_dates"])
    assert "Mr. Kashif Raza" in a["names"]
    assert "not verified evidence" in a["disclaimer"]
    assert d["analysis_mode"] == "demo"


def test_upload_docx_and_txt(client, citizen):
    h, _ = citizen
    r = client.post("/api/documents", data={"analyze": "true"}, files={"file": ("agreement.docx", _docx(AGREEMENT), "application/octet-stream")}, headers=h)
    assert r.status_code == 201
    full = client.get(f"/api/documents/{r.json()['id']}", headers=h).json()
    assert "security deposit" in full["extracted_text"]
    titles = {c["title"] for c in full["analysis"]["important_clauses"]}
    assert {"Payment", "Termination"} <= titles
    r = client.post("/api/documents", files={"file": ("notes.txt", "اردو متن اور English text".encode(), "text/plain")}, headers=h)
    assert r.status_code == 201


def test_image_ocr(client, citizen):
    h, _ = citizen
    r = client.post("/api/documents", files={"file": ("scan.png", _png_with_text("RECEIPT TOTAL 5000"), "image/png")}, headers=h)
    assert r.status_code == 201
    d = client.get(f"/api/documents/{r.json()['id']}", headers=h).json()
    assert d["ocr_used"] is True
    assert "RECEIPT" in (d["extracted_text"] or "").upper()


def test_rejects_bad_files(client, citizen):
    h, _ = citizen
    assert client.post("/api/documents", files={"file": ("virus.exe", b"MZ\x90\x00", "application/octet-stream")}, headers=h).status_code == 422
    # extension spoofing
    r = client.post("/api/documents", files={"file": ("fake.pdf", b"MZ this is not a pdf", "application/pdf")}, headers=h)
    assert r.status_code == 422 and "does not match" in r.json()["detail"]
    assert client.post("/api/documents", files={"file": ("empty.txt", b"", "text/plain")}, headers=h).status_code == 422
    big = b"%PDF-" + b"0" * (16 * 1024 * 1024)
    r = client.post("/api/documents", files={"file": ("big.pdf", big, "application/pdf")}, headers=h)
    assert r.status_code == 422 and "limit" in r.json()["detail"]


def test_filename_sanitised(client, citizen):
    h, _ = citizen
    r = client.post("/api/documents", files={"file": ("../../etc/pass wd.txt", b"hello world", "text/plain")}, headers=h)
    assert r.status_code == 201 and r.json()["original_filename"] == "pass wd.txt"


def test_search_preview_download_delete(client, citizen):
    h, _ = citizen
    d = client.post("/api/documents", files={"file": ("contract.txt", AGREEMENT.encode(), "text/plain")}, headers=h).json()
    res = client.get("/api/documents", params={"q": "security deposit"}, headers=h).json()
    assert res and "security deposit" in res[0]["match_snippet"].lower()
    r = client.get(f"/api/documents/{d['id']}/file", params={"inline": True}, headers=h)
    assert r.status_code == 200 and r.content.startswith(b"TENANCY") and r.headers["content-disposition"].startswith("inline")
    assert client.delete(f"/api/documents/{d['id']}", headers=h).status_code == 204
    assert client.get(f"/api/documents/{d['id']}", headers=h).status_code == 404


def test_document_attached_to_complaint_and_officer_notified(client, citizen, admin_h, officer_h):
    from conftest import make_submitted_complaint

    h, _ = citizen
    c = make_submitted_complaint(client, h)
    oid = client.get("/api/admin/officers", headers=admin_h).json()[0]["id"]
    client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": oid}, headers=admin_h)
    d = client.post("/api/documents", data={"complaint_id": str(c["id"])}, files={"file": ("slip.txt", b"salary slip", "text/plain")}, headers=h).json()
    assert client.get(f"/api/documents/{d['id']}/file", headers=officer_h).status_code == 200
    assert any("New document" in n["title"] for n in client.get("/api/notifications", headers=officer_h).json()["items"])
    assert client.get(f"/api/complaints/{c['id']}", headers=h).json()["documents"][0]["id"] == d["id"]
