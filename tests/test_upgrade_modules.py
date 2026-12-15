"""Upgrade modules: legal drafts, notification preferences/pending tasks,
analytics, background document analysis, microphone permissions header."""
from conftest import login, make_submitted_complaint, register


def _generate(client, h, **over):
    body = {"template": "formal_letter",
            "fields": {"recipient": "HR Manager, Crescent Traders Ltd",
                       "subject": "Unpaid salary for August to October 2026",
                       "facts": "My salary of Rs. 50,000 per month has not been paid since 1 August 2026.",
                       "requested_action": "release my outstanding salary and confirm in writing"},
            **over}
    r = client.post("/api/drafts/generate", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_draft_templates_and_generation(client, citizen):
    h, _ = citizen
    r = client.get("/api/drafts/templates", headers=h)
    assert r.status_code == 200
    ids = {t["id"] for t in r.json()["templates"]}
    assert ids == {"complaint_summary", "formal_letter", "application_draft"}

    d = _generate(client, h)
    assert "professional review" in d["notice"]
    assert "professional review" in d["content"]
    assert "Crescent Traders" in d["content"]
    assert "Rs. 50,000" in d["content"]
    # No fabricated legal provisions/citations are inserted.
    assert "Section " not in d["content"] and "Article " not in d["content"]
    assert d["generation_mode"] == "template"

    listed = client.get("/api/drafts", headers=h).json()
    assert any(x["id"] == d["id"] for x in listed)


def test_draft_from_own_complaint_and_placeholder(client, citizen):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    r = client.post("/api/drafts/generate",
                    json={"template": "complaint_summary", "complaint_id": c["id"], "fields": {}},
                    headers=h)
    assert r.status_code == 201, r.text
    content = r.json()["content"]
    assert c["reference_no"] in content
    assert "[Describe what happened" in content  # missing facts stay a placeholder, not invented


def test_draft_owner_isolation_and_crud(client, citizen):
    h, _ = citizen
    d = _generate(client, h)
    h2, _ = register(client)
    assert client.get(f"/api/drafts/{d['id']}", headers=h2).status_code == 404
    assert client.patch(f"/api/drafts/{d['id']}", json={"title": "x"}, headers=h2).status_code == 404
    assert client.delete(f"/api/drafts/{d['id']}", headers=h2).status_code == 404
    assert client.get(f"/api/drafts/{d['id']}/export.pdf", headers=h2).status_code == 404
    assert client.get("/api/drafts").status_code == 401

    r = client.patch(f"/api/drafts/{d['id']}", json={"title": "Edited title", "content": "Edited body"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Edited title"
    assert client.delete(f"/api/drafts/{d['id']}", headers=h).status_code == 204
    assert client.get(f"/api/drafts/{d['id']}", headers=h).status_code == 404


def test_draft_export_pdf_and_docx(client, citizen):
    h, _ = citizen
    d = _generate(client, h)
    r = client.get(f"/api/drafts/{d['id']}/export.pdf", headers=h)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"
    r = client.get(f"/api/drafts/{d['id']}/export.docx", headers=h)
    assert r.status_code == 200
    assert "wordprocessingml" in r.headers["content-type"]
    assert r.content[:2] == b"PK"  # docx is a zip


def test_notification_preferences_round_trip_and_gating(client, citizen):
    h, me = citizen
    r = client.get("/api/notifications/preferences", headers=h)
    assert r.json() == {"complaint_updates": True, "consultation_reminders": True, "pending_tasks": True}

    r = client.put("/api/notifications/preferences", json={"complaint_updates": False}, headers=h)
    assert r.status_code == 200
    assert r.json()["complaint_updates"] is False
    assert r.json()["consultation_reminders"] is True

    # With complaint updates off, submitting a complaint creates no such notification.
    before = client.get("/api/notifications?limit=200", headers=h).json()["items"]
    make_submitted_complaint(client, h)
    after = client.get("/api/notifications?limit=200", headers=h).json()["items"]
    new_types = {n["type"] for n in after} - {n["type"] for n in before}
    assert "complaint_submitted" not in new_types

    client.put("/api/notifications/preferences", json={"complaint_updates": True}, headers=h)
    assert client.get("/api/notifications/preferences", headers=h).json()["complaint_updates"] is True


def test_pending_tasks_from_real_records(client, citizen):
    h, _ = citizen
    r = client.post("/api/complaints", json={"title": "Draft about deposit", "category": "property",
                                             "description": "Landlord has not returned my deposit.",
                                             "consent_given": True}, headers=h)
    assert r.status_code == 201, r.text
    tasks = client.get("/api/notifications/pending-tasks", headers=h).json()
    assert tasks["enabled"] is True
    assert any(t["kind"] == "draft_complaint" for t in tasks["items"])

    client.put("/api/notifications/preferences", json={"pending_tasks": False}, headers=h)
    tasks = client.get("/api/notifications/pending-tasks", headers=h).json()
    assert tasks == {"enabled": False, "items": []}


def test_analytics_overview_shape_and_scope(client, citizen, admin_h):
    h, _ = citizen
    make_submitted_complaint(client, h)
    r = client.get("/api/analytics/overview?months=6", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["scope"] == "own"
    assert data["totals"]["complaints"] >= 1
    assert len(data["monthly_trend"]) == 6
    assert {"month", "complaints", "submitted", "cases"} <= set(data["monthly_trend"][0])
    assert isinstance(data["complaints_by_category"], list)
    assert isinstance(data["complaints_by_status"], list)
    assert isinstance(data["cases_by_status"], list)

    # Admin performance is admin-only.
    assert client.get("/api/analytics/admin", headers=h).status_code == 403
    r = client.get("/api/analytics/admin", headers=admin_h)
    assert r.status_code == 200, r.text
    assert r.json()["scope"] == "platform"
    assert r.json()["admin"]["users_total"] >= 1
    assert "unassigned_open_complaints" in r.json()["admin"]


def test_background_document_analysis(client, citizen):
    h, _ = citizen
    text = ("Employment agreement between Crescent Traders Ltd and the employee. "
            "Salary Rs. 50,000 per month payable on the 5th of each month. "
            "Notice period is one month for either party. Signed on 1 August 2026.")
    r = client.post("/api/documents",
                    data={"analyze": "true", "analyze_in_background": "true", "category": "contract"},
                    files={"file": ("agreement.txt", text.encode(), "text/plain")}, headers=h)
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    # TestClient runs background tasks before returning, so analysis is stored.
    full = client.get(f"/api/documents/{doc_id}", headers=h).json()
    assert full["analysis_status"] == "completed"
    assert full["analysis"] and full["analysis"]["summary"]


def test_microphone_permissions_policy(client):
    r = client.get("/api/health")
    assert "microphone=(self)" in r.headers.get("permissions-policy", "")
