SITUATION = ("I joined Crescent Traders Ltd on 1 March 2024 as an accountant. My salary of Rs. 70,000 has not been paid since 1 August 2026. "
             "On 5 October 2026 I emailed HR asking for payment. On 20 October 2026 my manager Mr. Kamran Ali said I would be terminated.")


def _case(client, h, **over):
    r = client.post("/api/cases", json={"title": "Unpaid salary", "situation": SITUATION, "consent_given": True, **over}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_case_preparation_workspace(client, citizen):
    h, _ = citizen
    c = _case(client, h)
    assert c["category"] == "employment" and c["ai_mode"] == "demo"
    assert {"2024-03-01", "2026-08-01", "2026-10-05", "2026-10-20"} <= {d["date"] for d in c["important_dates"]}
    assert any("Kamran Ali" in p["name"] for p in c["parties"])
    for f in ("missing_information", "lawyer_questions", "preparation_steps", "unresolved_questions", "main_issues"):
        assert c[f], f
    # user edits are saved and flagged
    r = client.patch(f"/api/cases/{c['id']}", json={"lawyer_questions": ["Can I claim interest?", "  "], "overview": "My own overview"}, headers=h).json()
    assert r["lawyer_questions"] == ["Can I claim interest?"] and r["overview"] == "My own overview" and r["user_edited_at"]


def test_case_requires_consent(client, citizen):
    h, _ = citizen
    r = client.post("/api/cases", json={"title": "x case", "situation": SITUATION, "consent_given": False}, headers=h)
    assert r.status_code == 422


def test_ai_timeline_extraction_and_crud(client, citizen):
    h, _ = citizen
    c = _case(client, h)
    r = client.post(f"/api/cases/{c['id']}/timeline/extract", headers=h).json()
    evs = r["created"]
    assert len(evs) >= 4 and all(e["verification_status"] == "unverified" and e["source"] == "ai" for e in evs)
    assert {"payment", "communication"} & {e["category"] for e in evs}
    # running again does not duplicate
    assert client.post(f"/api/cases/{c['id']}/timeline/extract", headers=h).json()["created"] == []
    e = evs[0]
    u = client.patch(f"/api/cases/{c['id']}/timeline/{e['id']}", json={"verification_status": "user_confirmed", "title": "Joined employer"}, headers=h).json()
    assert u["verification_status"] == "user_confirmed"
    new = client.post(f"/api/cases/{c['id']}/timeline", json={"title": "Visited labour office", "event_date": "2026-11-02", "category": "legal"}, headers=h).json()
    assert new["source"] == "user"
    case = client.get(f"/api/cases/{c['id']}", headers=h).json()
    dates = [x["event_date"] for x in case["events"] if x["event_date"]]
    assert dates == sorted(dates)
    assert client.delete(f"/api/cases/{c['id']}/timeline/{new['id']}", headers=h).status_code == 204


def test_timeline_from_documents_links_document(client, citizen):
    h, _ = citizen
    c = _case(client, h)
    d = client.post("/api/documents", data={"case_id": str(c["id"])}, files={"file": ("letter.txt", b"Termination letter issued on 25 October 2026 by HR.", "text/plain")}, headers=h).json()
    evs = client.post(f"/api/cases/{c['id']}/timeline/extract", headers=h).json()["created"]
    assert any(e["document_id"] == d["id"] and e["event_date"] == "2026-10-25" for e in evs)


def test_evidence_links_to_timeline(client, citizen):
    h, _ = citizen
    c = _case(client, h, generate=False)
    ev = client.post(f"/api/cases/{c['id']}/timeline", json={"title": "Emailed HR", "event_date": "2026-10-05"}, headers=h).json()
    d = client.post("/api/documents", files={"file": ("email.txt", b"email to HR", "text/plain")}, headers=h).json()
    e = client.post(f"/api/cases/{c['id']}/evidence", json={"title": "HR email", "category": "correspondence", "document_id": d["id"],
                                                            "event_ids": [ev["id"]], "private_notes": "Sent from personal email"}, headers=h)
    assert e.status_code == 201
    assert e.json()["event_ids"] == [ev["id"]] and e.json()["document"]["id"] == d["id"]
    assert client.get(f"/api/cases/{c['id']}/evidence", params={"q": "personal"}, headers=h).json()
    assert client.get(f"/api/cases/{c['id']}/evidence", params={"category": "photo"}, headers=h).json() == []
    # event from another case is rejected
    other = _case(client, h, generate=False)
    oev = client.post(f"/api/cases/{other['id']}/timeline", json={"title": "Other"}, headers=h).json()
    assert client.post(f"/api/cases/{c['id']}/evidence", json={"title": "Bad", "event_ids": [oev["id"]]}, headers=h).status_code == 422


def test_reports(client, citizen):
    h, _ = citizen
    c = _case(client, h)
    rep = client.get(f"/api/cases/{c['id']}/report", headers=h).json()
    assert rep["disclaimers"] and rep["general_procedures"]
    assert all(r["verification_status"] in ("verified_text", "metadata_only", "unverified") for r in rep["references"])
    for path in ("briefing.pdf", "report.pdf"):
        r = client.get(f"/api/cases/{c['id']}/{path}", headers=h)
        assert r.status_code == 200 and r.content[:5] == b"%PDF-"


def test_consultation_flow(client, citizen, lawyer_h):
    from datetime import datetime, timedelta, timezone

    h, _ = citizen
    c = _case(client, h)
    pros = client.get("/api/users/professionals", headers=h).json()
    lawyer = next(p for p in pros if p["is_demo"])
    r = client.post("/api/consultations", json={"topic": "Unpaid wages advice", "case_id": c["id"], "professional_id": lawyer["id"], "share_case": True}, headers=h)
    cid = r.json()["id"]
    assert client.get(f"/api/cases/{c['id']}", headers=lawyer_h).status_code == 200  # shared via consultation
    assert client.post(f"/api/consultations/{cid}/action", json={"action": "schedule", "scheduled_at": "2030-01-01T10:00:00Z"}, headers=lawyer_h).status_code == 409
    client.post(f"/api/consultations/{cid}/action", json={"action": "accept"}, headers=lawyer_h)
    soon = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    assert client.post(f"/api/consultations/{cid}/action", json={"action": "schedule", "scheduled_at": soon}, headers=lawyer_h).json()["status"] == "scheduled"
    client.post(f"/api/consultations/{cid}/notes", json={"content": "Bring salary slips", "shared_with_client": True}, headers=lawyer_h)
    client.post(f"/api/consultations/{cid}/notes", json={"content": "Private: strong claim"}, headers=lawyer_h)
    notes = client.get(f"/api/consultations/{cid}/notes", headers=h).json()
    assert [n["content"] for n in notes] == ["Bring salary slips"]
    assert client.post(f"/api/consultations/{cid}/notes", json={"content": "client note"}, headers=h).status_code == 403
    from app.db import SessionLocal
    from app.routers.consultations import send_due_reminders

    with SessionLocal() as db:
        assert send_due_reminders(db) >= 1
    assert any(n["type"] == "consultation_reminder" for n in client.get("/api/notifications", headers=h).json()["items"])
    assert client.get("/api/dashboard/citizen", headers=h).json()["upcoming_consultations"]
