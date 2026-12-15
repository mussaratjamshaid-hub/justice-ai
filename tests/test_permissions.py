"""Object-level authorization: citizens, officers, professionals and admins."""
from conftest import make_submitted_complaint, register

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_citizen_cannot_access_other_citizens_complaint(client, citizen):
    h1, _ = citizen
    h2, _ = register(client)
    c = make_submitted_complaint(client, h1)
    assert client.get(f"/api/complaints/{c['id']}", headers=h2).status_code == 404
    assert client.patch(f"/api/complaints/{c['id']}", json={"title": "hijack attempt"}, headers=h2).status_code == 404
    assert client.post(f"/api/complaints/{c['id']}/withdraw", json={"note": "hijack"}, headers=h2).status_code == 404
    assert client.get(f"/api/complaints/{c['id']}/summary.pdf", headers=h2).status_code == 404


def test_officer_only_sees_assigned(client, citizen, admin_h, officer_h):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    assert client.get(f"/api/complaints/{c['id']}", headers=officer_h).status_code == 404
    assert client.post(f"/api/officer/complaints/{c['id']}/status", json={"status": "under_review"}, headers=officer_h).status_code == 404
    oid = client.get("/api/admin/officers", headers=admin_h).json()[0]["id"]
    client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": oid}, headers=admin_h)
    r = client.get(f"/api/complaints/{c['id']}", headers=officer_h)
    assert r.status_code == 200 and r.json()["description"]
    # officers cannot edit complainant content
    assert client.patch(f"/api/complaints/{c['id']}", json={"title": "officer edit"}, headers=officer_h).status_code == 404


def test_reassignment_revokes_previous_officer(client, citizen, admin_h, officer_h):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    oid = client.get("/api/admin/officers", headers=admin_h).json()[0]["id"]
    client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": oid}, headers=admin_h)
    r = client.post("/api/admin/users", json={"email": "officer2@example.com", "full_name": "Second Officer", "role": "complaint_officer",
                                              "temporary_password": "Officer22A"}, headers=admin_h)
    assert r.status_code == 201
    client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": r.json()["id"]}, headers=admin_h)
    assert client.get(f"/api/complaints/{c['id']}", headers=officer_h).status_code == 404


def test_admin_gets_metadata_only_and_sensitive_access_is_audited(client, citizen, admin_h):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    rows = client.get("/api/admin/complaints", headers=admin_h).json()
    row = next(r for r in rows if r["id"] == c["id"])
    assert "description" not in row and "involved_party" not in row
    # the citizen-facing endpoint does not serve admins either
    assert client.get(f"/api/complaints/{c['id']}", headers=admin_h).status_code == 404
    assert client.post(f"/api/admin/complaints/{c['id']}/sensitive-access", json={"reason": "short"}, headers=admin_h).status_code == 422
    r = client.post(f"/api/admin/complaints/{c['id']}/sensitive-access", json={"reason": "Investigating an abuse report about this complaint"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["description"]
    logs = client.get("/api/admin/audit-logs", params={"action": "sensitive_access"}, headers=admin_h).json()["items"]
    assert any(l["entity_id"] == str(c["id"]) and l["sensitive"] for l in logs)
    assert any("administrator accessed" in n["title"].lower() for n in client.get("/api/notifications", headers=h).json()["items"])


def test_admin_cannot_read_private_documents(client, citizen, admin_h):
    h, _ = citizen
    doc = client.post("/api/documents", files={"file": ("note.txt", b"private evidence text", "text/plain")}, headers=h).json()
    assert client.get(f"/api/documents/{doc['id']}", headers=admin_h).status_code == 404
    assert client.get(f"/api/documents/{doc['id']}/file", headers=admin_h).status_code == 404


def test_professional_access_requires_grant(client, citizen, lawyer_h):
    h, _ = citizen
    case = client.post("/api/cases", json={"title": "My case", "situation": "My landlord refuses to return my deposit of Rs. 80,000 since 1 July 2026.",
                                           "consent_given": True}, headers=h).json()
    doc = client.post("/api/documents", data={"case_id": str(case["id"])}, files={"file": ("agreement.txt", b"Tenancy agreement text", "text/plain")}, headers=h).json()
    assert client.get(f"/api/cases/{case['id']}", headers=lawyer_h).status_code == 404
    lawyer_id = client.get("/api/auth/me", headers=lawyer_h).json()["id"]
    g = client.post(f"/api/cases/{case['id']}/grants", json={"professional_id": lawyer_id, "include_documents": False}, headers=h).json()
    r = client.get(f"/api/cases/{case['id']}", headers=lawyer_h)
    assert r.status_code == 200 and r.json()["documents"] == [] and r.json()["is_owner"] is False
    assert client.get(f"/api/documents/{doc['id']}", headers=lawyer_h).status_code == 404
    client.post(f"/api/cases/{case['id']}/grants", json={"professional_id": lawyer_id, "include_documents": True}, headers=h)
    assert client.get(f"/api/documents/{doc['id']}", headers=lawyer_h).status_code == 200
    # professionals cannot modify the case
    assert client.patch(f"/api/cases/{case['id']}", json={"title": "hijacked title"}, headers=lawyer_h).status_code == 404
    client.delete(f"/api/cases/{case['id']}/grants/{g['id']}", headers=h)
    assert client.get(f"/api/cases/{case['id']}", headers=lawyer_h).status_code == 404


def test_cannot_share_with_unverified_professional(client, citizen):
    h, _ = citizen
    _, pro = register(client, role="legal_professional")
    case = client.post("/api/cases", json={"title": "Case", "situation": "A situation that is long enough to save.", "consent_given": True, "generate": False}, headers=h).json()
    assert client.post(f"/api/cases/{case['id']}/grants", json={"professional_id": pro["id"]}, headers=h).status_code == 422


def test_cannot_attach_to_someone_elses_case(client, citizen):
    h1, _ = citizen
    h2, _ = register(client)
    case = client.post("/api/cases", json={"title": "Case", "situation": "A situation that is long enough to save.", "consent_given": True, "generate": False}, headers=h1).json()
    r = client.post("/api/documents", data={"case_id": str(case["id"])}, files={"file": ("a.png", PNG, "image/png")}, headers=h2)
    assert r.status_code == 404
