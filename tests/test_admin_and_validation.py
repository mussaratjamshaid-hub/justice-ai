from conftest import make_submitted_complaint, register

ADMIN_GETS = ["/api/admin/overview", "/api/admin/complaints", "/api/admin/users", "/api/admin/officers", "/api/admin/audit-logs",
              "/api/admin/ai-usage", "/api/admin/legal-sources", "/api/admin/portals", "/api/admin/professionals"]


def test_non_admins_are_forbidden(client, citizen, officer_h, lawyer_h):
    h, _ = citizen
    for hh in (h, officer_h, lawyer_h):
        for p in ADMIN_GETS:
            assert client.get(p, headers=hh).status_code == 403, p
    assert client.get("/api/officer/complaints", headers=h).status_code == 403


def test_overview_and_assignment(client, citizen, admin_h):
    h, _ = citizen
    c = make_submitted_complaint(client, h)
    ov = client.get("/api/admin/overview", headers=admin_h).json()
    assert ov["complaints_total"] >= 1 and len(ov["submissions_last_30_days"]) == 30 and ov["users_by_role"]["administrator"] >= 1
    unassigned = client.get("/api/admin/complaints", params={"unassigned": True}, headers=admin_h).json()
    assert c["id"] in [x["id"] for x in unassigned]
    _, other = register(client)
    assert client.post(f"/api/admin/complaints/{c['id']}/assign", json={"officer_id": other["id"]}, headers=admin_h).status_code == 422


def test_user_management(client, admin_h):
    h, u = register(client)
    r = client.patch(f"/api/admin/users/{u['id']}", json={"is_active": False}, headers=admin_h)
    assert r.json()["is_active"] is False
    assert client.get("/api/auth/me", headers=h).status_code == 401
    me = client.get("/api/auth/me", headers=admin_h).json()
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "citizen"}, headers=admin_h).status_code == 409


def test_professional_verification(client, admin_h):
    h, pro = register(client, role="legal_professional")
    assert pro["profile"]["professional_status"] == "pending"
    # cannot verify without bar details
    assert client.post(f"/api/admin/professionals/{pro['id']}/decision", json={"decision": "verified"}, headers=admin_h).status_code == 422
    client.post("/api/users/me/professional-verification", json={"bar_council": "Punjab Bar Council", "bar_enrollment_no": "LHR-1234"}, headers=h)
    r = client.post(f"/api/admin/professionals/{pro['id']}/decision", json={"decision": "verified"}, headers=admin_h)
    assert r.json()["profile"]["professional_status"] == "verified"
    assert any(p["id"] == pro["id"] for p in client.get("/api/users/professionals", headers=h).json())


def test_knowledge_base_ingestion_and_retrieval(client, admin_h, citizen):
    text = ("THE EXAMPLE TENANCY RULES, 2026\nSection 1. Short title.\nThese rules may be called the Example Tenancy Rules.\n"
            "Section 2. Security deposit.\nA landlord shall refund the security deposit to the tenant within thirty days of vacation of the premises.\n")
    r = client.post("/api/admin/legal-sources", json={"slug": "example-tenancy-rules", "title": "Example Tenancy Rules, 2026 (test fixture)",
                                                      "categories": ["tenancy"], "verification_status": "verified_text", "text": text,
                                                      "official_url": "https://example.gov.pk/rules"}, headers=admin_h)
    assert r.status_code == 201 and r.json()["official_text_chunks"] >= 2
    h, _ = citizen
    s = client.post("/api/assistant/ask", json={"question": "Landlord refuses to refund security deposit after vacation of premises"}, headers=h).json()["message"]["structured"]
    titles = [x["source_title"] for x in s["references"]]
    assert "Example Tenancy Rules, 2026 (test fixture)" in titles
    ref = next(x for x in s["references"] if x["source_title"].startswith("Example"))
    assert ref["is_official_text"] and ref["requires_verification"] is False and "thirty days" in ref["excerpt"] or ref["heading"]
    # verified_text needs actual text
    assert client.post("/api/admin/legal-sources", json={"slug": "no-text", "title": "No text law", "verification_status": "verified_text"}, headers=admin_h).status_code == 422
    # deactivating removes it from retrieval
    client.patch(f"/api/admin/legal-sources/{r.json()['id']}", json={"is_active": False}, headers=admin_h)
    s2 = client.post("/api/assistant/ask", json={"question": "Landlord refuses to refund security deposit after vacation of premises"}, headers=h).json()["message"]["structured"]
    assert all(not x["source_title"].startswith("Example") for x in s2["references"])


def test_portal_directory(client, admin_h):
    portals = client.get("/api/directory/portals").json()
    slugs = {p["slug"] for p in portals}
    assert {"pakistan-citizen-portal", "wafaqi-mohtasib", "ombudsman-punjab", "nccia", "fospah", "punjab-consumer-protection"} <= slugs
    for p in portals:
        assert p["website"].startswith("https://")
        assert p["supports_direct_submission"] is False  # no unofficial integrations
        if p["verification_status"] == "verified":
            assert p["last_verified_at"] and p["verification_source"]
    assert all("cybercrime" in p["categories"] for p in client.get("/api/directory/portals", params={"category": "cybercrime"}).json())
    body = {"slug": "test-portal", "name": "Test Portal", "website": "https://example.gov.pk", "verification_status": "verified"}
    assert client.post("/api/admin/portals", json=body, headers=admin_h).status_code == 422
    body |= {"verification_source": "Checked official site", "last_verified_at": "2026-12-01"}
    assert client.post("/api/admin/portals", json=body, headers=admin_h).status_code == 201


def test_validation_errors(client, citizen):
    h, _ = citizen
    cases = [
        {"title": "x"},                                                     # too short
        {"title": "Valid title", "incident_date": "2999-01-01"},            # future date
        {"title": "Valid title", "category": "nonexistent"},                # unknown category
        {"title": "Valid title", "preferred_language": "fr"},               # unsupported language
        {"title": "T" * 300},                                                # too long
    ]
    for body in cases:
        r = client.post("/api/complaints", json=body, headers=h)
        assert r.status_code == 422, body
        assert "detail" in r.json()
    assert client.post("/api/auth/register", json={"email": "not-an-email", "password": "GoodPass1", "full_name": "X", "accept_terms": True}).status_code == 422
    assert client.post("/api/assistant/ask", json={"question": "hi"}, headers=h).status_code == 422
    assert client.patch("/api/users/me", json={"phone": "<script>"}, headers=h).status_code == 422


def test_rate_limiting(client, monkeypatch):
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit.get_settings(), "RATE_LIMIT_AUTH", 3)
    codes = [client.post("/api/auth/login", json={"email": "rl@example.com", "password": "x"}).status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3] == 429


def test_security_headers_and_health(client):
    r = client.get("/api/health")
    assert r.json()["status"] == "ok"
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"


def test_retention_purges_abandoned_drafts(client, citizen, admin_h):
    from datetime import datetime, timedelta, timezone

    from app.db import SessionLocal
    from app.models import Complaint

    h, _ = citizen
    old = client.post("/api/complaints", json={"title": "Old abandoned draft"}, headers=h).json()
    fresh = client.post("/api/complaints", json={"title": "Fresh draft"}, headers=h).json()
    with SessionLocal() as db:
        c = db.get(Complaint, old["id"])
        c.updated_at = datetime.now(timezone.utc) - timedelta(days=400)
        db.commit()
    r = client.post("/api/admin/jobs/retention", headers=admin_h).json()
    assert r["drafts"] >= 1
    assert client.get(f"/api/complaints/{old['id']}", headers=h).status_code == 404
    assert client.get(f"/api/complaints/{fresh['id']}/summary.pdf", headers=h).status_code == 200
