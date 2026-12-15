import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

_tmp = tempfile.mkdtemp(prefix="jai-test-")
os.environ.update(
    ENV="test",
    DATABASE_URL=f"sqlite:///{_tmp}/test.db",
    UPLOAD_DIR=f"{_tmp}/uploads",
    SEED_DEMO_DATA="true",
    GEMINI_API_KEY="",
    SMTP_HOST="",
    SECRET_KEY="test-secret-key-that-is-long-enough-1234567890",
    RATE_LIMIT_AUTH="1000",
    RATE_LIMIT_AI="1000",
)

import itertools  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402

DEMO_PW = "Demo@12345"
_counter = itertools.count()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()
    yield


def login(client, email, password=DEMO_PW):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def register(client, *, role="citizen", verify=True, consent=True, password="Str0ngPass!"):
    email = f"user{next(_counter)}_{role}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": "Test User",
                                                "role": role, "accept_terms": True})
    assert r.status_code == 201, r.text
    if verify:
        token = r.json()["dev_link"].split("token=")[1]
        assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    h = login(client, email, password)
    if consent:
        client.patch("/api/users/me", json={"ai_processing_consent": True}, headers=h)
    me = client.get("/api/auth/me", headers=h).json()
    return h, me


@pytest.fixture
def citizen(client):
    return register(client)


@pytest.fixture
def admin_h(client):
    return login(client, "admin@demo.justice-ai.pk")


@pytest.fixture
def officer_h(client):
    return login(client, "officer@demo.justice-ai.pk")


@pytest.fixture
def lawyer_h(client):
    return login(client, "lawyer@demo.justice-ai.pk")


def make_submitted_complaint(client, h, **over):
    body = {"title": "Unpaid wages from employer", "category": "workplace",
            "description": "My employer Crescent Traders Ltd has not paid my salary of Rs. 50,000 since 1 August 2026. I emailed HR on 5 October 2026.",
            "incident_date": "2026-08-01", "location": "Lahore", "involved_party": "Crescent Traders Ltd", "consent_given": True, **over}
    r = client.post("/api/complaints", json=body, headers=h)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    r = client.post(f"/api/complaints/{cid}/submit", headers=h)
    assert r.status_code == 200, r.text
    return r.json()
