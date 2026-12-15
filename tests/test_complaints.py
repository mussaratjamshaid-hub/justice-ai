import re

from conftest import make_submitted_complaint, register


def test_submit_generates_reference_summary_and_next_steps(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    assert re.fullmatch(r"JAI-\d{4}-[A-Z2-9]{6}", c["reference_no"])
    assert c["status"] == "submitted"
    assert c["submitted_at"]
    assert c["ai_summary"]
    assert c["ai_mode"] == "demo"
    assert c["ai_next_steps"]
    assert "NOT automatically filed" in c["notice"]
    # suggested portals only come from the directory
    slugs = {p["slug"] for p in client.get("/api/directory/portals").json()}
    assert set(c["ai_suggested_portals"]) <= slugs
    assert [h_["to_status"] for h_ in c["history"]] == ["draft", "submitted"]


def test_submission_confirmation_notification(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    items = client.get("/api/notifications", headers=h).json()["items"]
    assert any(c["reference_no"] in n["title"] for n in items)


def test_submit_requires_verified_email(client):
    h, _ = register(client, verify=False)
    cid = client.post("/api/complaints", json={"title": "Unverified complaint", "description": "d" * 40, "consent_given": True}, headers=h).json()["id"]
    r = client.post(f"/api/complaints/{cid}/submit", headers=h)
    assert r.status_code == 403 and "verify" in r.json()["detail"].lower()


def test_submit_requires_consent_and_description(client, citizen):
    h, _ = citizen
    cid = client.post("/api/complaints", json={"title": "No consent yet", "description": "d" * 40}, headers=h).json()["id"]
    assert client.post(f"/api/complaints/{cid}/submit", headers=h).status_code == 422
    client.patch(f"/api/complaints/{cid}", json={"consent_given": True, "description": "short"}, headers=h)
    assert client.post(f"/api/complaints/{cid}/submit", headers=h).status_code == 422


def test_ai_assigns_category_when_missing(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h, category=None, title="Someone hacked my Facebook",
                                 description="Someone hacked my Facebook account and is sending blackmail messages to my family on WhatsApp since 3 September 2026.")
    assert c["category"] == "cybercrime"
    assert "nccia" in c["ai_suggested_portals"]


def test_edit_draft_and_upload_rules(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    assert client.patch(f"/api/complaints/{c['id']}", json={"title": "Changed title"}, headers=h).status_code == 409
    assert client.delete(f"/api/complaints/{c['id']}", headers=h).status_code == 409
    d = client.post("/api/complaints", json={"title": "A draft to delete"}, headers=h).json()
    assert client.patch(f"/api/complaints/{d['id']}", json={"title": "Edited draft"}, headers=h).json()["title"] == "Edited draft"
    assert client.delete(f"/api/complaints/{d['id']}", headers=h).status_code == 204


def test_withdraw(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    r = client.post(f"/api/complaints/{c['id']}/withdraw", json={"note": "Resolved privately"}, headers=h)
    assert r.json()["status"] == "withdrawn"
    assert client.post(f"/api/complaints/{c['id']}/withdraw", json={"note": "again"}, headers=h).status_code == 409


def test_full_status_workflow_with_officer(client, citizen, admin_h, officer_h):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    officers = client.get("/api/admin/officers", headers=admin_h).json()
    client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": officers[0]["id"]}, headers=admin_h)
    # invalid jump
    assert client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": "resolved"}, headers=officer_h).status_code == 409
    for st in ("under_review",):
        assert client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": st}, headers=officer_h).status_code == 200
    # info request needs a note
    assert client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": "additional_info_required"}, headers=officer_h).status_code == 422
    client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": "additional_info_required", "note": "Please upload salary slips"}, headers=officer_h)
    # complainant can edit while info is required, then respond
    assert client.patch(f"/api/complaints/{c['id']}", json={"location": "Lahore Cantt"}, headers=h).status_code == 200
    assert client.post(f"/api/complaints/{c['id']}/respond", json={"note": "Uploaded the slips"}, headers=h).json()["status"] == "under_review"
    for st in ("referred", "resolved", "closed"):
        assert client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": st}, headers=officer_h).status_code == 200
    detail = client.get(f"/api/complaints/{c['id']}", headers=h).json()
    assert [x["to_status"] for x in detail["history"]] == ["draft", "submitted", "under_review", "additional_info_required", "under_review", "referred", "resolved", "closed"]
    notes = client.get("/api/notifications", headers=h).json()["items"]
    assert any("Please upload salary slips" in n["body"] for n in notes)


def test_summary_pdf(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    r = client.get(f"/api/complaints/{c['id']}/summary.pdf", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-"


def test_list_and_filter(client, citizen):
    h, _ = citizen
    make_submitted_complaint(client, h)
    client.post("/api/complaints", json={"title": "Just a draft one"}, headers=h)
    assert len(client.get("/api/complaints", params={"status_": "draft"}, headers=h).json()) == 1
    assert len(client.get("/api/complaints", params={"q": "wages"}, headers=h).json()) == 1
