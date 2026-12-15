from conftest import login, register


def test_register_verify_login_flow(client):
    r = client.post("/api/auth/register", json={"email": "Flow@Example.com", "password": "GoodPass1", "full_name": "Flow User", "accept_terms": True})
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "flow@example.com"
    assert body["user"]["email_verified"] is False
    assert "dev_link" in body  # SMTP not configured in tests -> dev link exposed
    h = login(client, "flow@example.com", "GoodPass1")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "citizen"
    token = body["dev_link"].split("token=")[1]
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    # tokens are single use
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 400
    assert client.get("/api/auth/me", headers=h).json()["email_verified"] is True


def test_password_is_hashed_not_stored_plain(client):
    from app.db import SessionLocal
    from app.models import User

    _, me = register(client)
    with SessionLocal() as db:
        u = db.get(User, me["id"])
        assert u.password_hash.startswith("$2") and "Str0ngPass!" not in u.password_hash


def test_weak_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": "weak@example.com", "password": "password", "full_name": "Weak", "accept_terms": True})
    assert r.status_code == 422
    assert "uppercase" in r.json()["detail"]


def test_terms_must_be_accepted(client):
    r = client.post("/api/auth/register", json={"email": "t@example.com", "password": "GoodPass1", "full_name": "T", "accept_terms": False})
    assert r.status_code == 422


def test_cannot_self_register_as_admin(client):
    r = client.post("/api/auth/register", json={"email": "evil@example.com", "password": "GoodPass1", "full_name": "Evil", "role": "administrator", "accept_terms": True})
    assert r.status_code == 422


def test_duplicate_email(client):
    body = {"email": "dup@example.com", "password": "GoodPass1", "full_name": "Dup", "accept_terms": True}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_wrong_password_and_lockout(client):
    client.post("/api/auth/register", json={"email": "lock@example.com", "password": "GoodPass1", "full_name": "Lock", "accept_terms": True})
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "lock@example.com", "password": "nope"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "lock@example.com", "password": "GoodPass1"}).status_code == 423


def test_unknown_user_same_error(client):
    r = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "whatever1A"})
    assert r.status_code == 401 and r.json()["detail"] == "Incorrect email or password"


def test_password_reset(client):
    client.post("/api/auth/register", json={"email": "reset@example.com", "password": "GoodPass1", "full_name": "Reset", "accept_terms": True})
    r = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    token = r.json()["dev_link"].split("token=")[1]
    # unknown email gets identical message and no link
    r2 = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r2.json()["message"] == r.json()["message"] and "dev_link" not in r2.json()
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "weak"}).status_code == 422
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPass99"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "reset@example.com", "password": "GoodPass1"}).status_code == 401
    login(client, "reset@example.com", "NewPass99")


def test_protected_endpoints_need_token(client):
    for path in ("/api/auth/me", "/api/complaints", "/api/cases", "/api/documents", "/api/notifications", "/api/dashboard/citizen"):
        assert client.get(path).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_profile_update_and_change_password(client):
    h, _ = register(client, password="FirstPass1")
    r = client.patch("/api/users/me", json={"city": "Karachi", "preferred_language": "ur"}, headers=h)
    assert r.json()["profile"]["city"] == "Karachi" and r.json()["preferred_language"] == "ur"
    assert client.post("/api/users/me/password", json={"current_password": "wrong", "new_password": "SecondPass2"}, headers=h).status_code == 400
    assert client.post("/api/users/me/password", json={"current_password": "FirstPass1", "new_password": "SecondPass2"}, headers=h).status_code == 200


def test_account_deletion(client):
    h, me = register(client, password="DeleteMe1")
    client.post("/api/complaints", json={"title": "Draft complaint here", "description": "x"}, headers=h)
    assert client.request("DELETE", "/api/users/me", json={"password": "DeleteMe1"}, headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401
