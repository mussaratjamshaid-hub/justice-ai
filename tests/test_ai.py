"""AI integration: demo mode, consent, reference integrity guards and live-mode wiring (mocked)."""
from conftest import register

from ai_engine.engine import AIEngine
from ai_engine.guards import enforce_reference_integrity
from ai_engine.schemas import LegalAnswer, Reference


def _answer(**over) -> LegalAnswer:
    base = dict(topic="employment", summary="Summary.", user_stated_facts=[], general_information=[], possible_rights=[],
                general_procedures=[], references=[], uncertainties=[], follow_up_questions=[], next_steps=[],
                consult_professional=True, urgency="low")
    return LegalAnswer(**{**base, **over})


def test_assistant_demo_answer_structure(client, citizen):
    h, _ = citizen
    r = client.post("/api/assistant/ask", json={"question": "My landlord will not return my security deposit after I vacated the flat."}, headers=h)
    assert r.status_code == 200
    s = r.json()["message"]["structured"]
    assert s["topic"] == "tenancy" and s["mode"] == "demo"
    for k in ("summary", "user_stated_facts", "possible_rights", "general_procedures", "uncertainties", "next_steps", "disclaimer"):
        assert s[k], k
    assert "not legal advice" in s["disclaimer"]
    assert all(ref["requires_verification"] for ref in s["references"] if ref["verification_status"] != "verified_text")
    # follow-up in same conversation
    cid = r.json()["conversation_id"]
    r2 = client.post("/api/assistant/ask", json={"question": "What documents should I collect?", "conversation_id": cid}, headers=h)
    assert r2.json()["conversation_id"] == cid
    conv = client.get(f"/api/assistant/conversations/{cid}", headers=h).json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant", "user", "assistant"]


def test_urdu_response(client, citizen):
    h, _ = citizen
    r = client.post("/api/assistant/ask", json={"question": "میرے شوہر نے طلاق دے دی ہے، حق مہر کا کیا ہوگا؟", "language": "ur"}, headers=h)
    s = r.json()["message"]["structured"]
    assert s["topic"] == "family"
    assert "قانونی" in s["disclaimer"] and any("؀" <= ch <= "ۿ" for ch in s["summary"])


def test_danger_sets_high_urgency(client, citizen):
    h, _ = citizen
    s = client.post("/api/assistant/ask", json={"question": "My husband is threatening to kill me and took my child"}, headers=h).json()["message"]["structured"]
    assert s["urgency"] == "high" and "15" in s["next_steps"][0]


def test_ai_requires_consent(client):
    h, _ = register(client, consent=False)
    assert client.post("/api/assistant/ask", json={"question": "What are my rights?"}, headers=h).status_code == 428
    client.patch("/api/users/me", json={"ai_processing_consent": True}, headers=h)
    assert client.post("/api/assistant/ask", json={"question": "What are my rights?"}, headers=h).status_code == 200


def test_conversation_privacy(client, citizen):
    h, _ = citizen
    h2, _ = register(client)
    cid = client.post("/api/assistant/ask", json={"question": "Consumer refund question for a faulty phone"}, headers=h).json()["conversation_id"]
    assert client.get(f"/api/assistant/conversations/{cid}", headers=h2).status_code == 404
    assert client.post("/api/assistant/ask", json={"question": "hijack", "conversation_id": cid}, headers=h2).status_code == 404


def test_guard_drops_fabricated_references_and_flags_citations():
    ans = _answer(
        references=[Reference(chunk_id=1, relevance="ok"), Reference(chunk_id=999, relevance="invented")],
        general_information=["Under Section 33-B of the Labour Act you can sue.", "Article 25 applies."],
    )
    out, report = enforce_reference_integrity(ans, {1: "Article 25 equality text"}, "en")
    assert [r.chunk_id for r in out.references] == [1]
    assert report["dropped_references"] == [999]
    assert "Section 33-B" in report["unverified_citations"][0]
    assert not any("Article 25" in c for c in report["unverified_citations"])
    assert any("could not be matched" in u for u in out.uncertainties)


def test_live_mode_wiring_with_mocked_gemini(monkeypatch):
    """Simulates Gemini returning a hallucinated reference: the engine must report
    mode=live, and the guard must strip the reference."""
    eng = AIEngine(None, "gemini-test", "embed-test", 768)

    class FakeLive:
        model = "gemini-test"
        embed_model = "embed-test"

        def generate_structured(self, system, prompt, schema, temperature=0.2):
            assert "NEVER invent laws" in system and "CONTEXT" in prompt
            return _answer(references=[Reference(chunk_id=12345, relevance="made up")], summary="Live summary")

    eng.live = FakeLive()
    res = eng.legal_answer("question", [], [{"chunk_id": 7, "source_title": "X", "verification_status": "metadata_only", "content": "text"}], "en")
    assert res.mode == "live" and res.prompt_name == "legal_assistant"
    out, rep = enforce_reference_integrity(res.output, {7: "text"})
    assert out.references == [] and rep["dropped_references"] == [12345]


def test_live_failure_falls_back_to_labelled_demo():
    from ai_engine.client import GeminiError

    eng = AIEngine(None, "m", "e", 768)

    class Broken:
        model = "m"

        def generate_structured(self, *a, **k):
            raise GeminiError("quota exceeded")

    eng.live = Broken()
    res = eng.timeline("Paid rent on 5 May 2026.", "en")
    assert res.mode == "demo_fallback" and "quota" in res.error
    assert res.output.events[0].date == "2026-05-05"


def test_ai_status_and_usage_logging(client, citizen, admin_h):
    h, _ = citizen
    assert client.get("/api/assistant/status").json()["mode"] == "demo"
    client.post("/api/assistant/ask", json={"question": "Bought a defective fridge, shop refuses refund"}, headers=h)
    usage = client.get("/api/admin/ai-usage", headers=admin_h).json()
    assert usage["total_calls"] >= 1 and any(f["feature"] == "legal_assistant" for f in usage["by_feature"])
    assert any(p.startswith("legal_assistant@") for p in usage["prompts"])
