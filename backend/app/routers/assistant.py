from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_engine.demo import TOPIC_LABEL, classify
from ai_engine.guards import disclaimer, enforce_reference_integrity
from app.core.deps import get_current_user, request_meta
from app.core.rate_limit import rate_limit
from app.db import get_db
from app.models import AIConversation, AIMessage, User
from app.schemas import AskIn
from app.services.ai import get_engine, log_usage, retrieve
from app.services.audit import audit

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


def require_ai_consent(user: User) -> None:
    if not (user.profile and user.profile.ai_processing_consent):
        raise HTTPException(
            status.HTTP_428_PRECONDITION_REQUIRED,
            "Please consent to AI processing of the information you share before using AI features.",
        )


def _conv(db: Session, user: User, cid: int) -> AIConversation:
    cv = db.get(AIConversation, cid)
    if not cv or cv.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return cv


def _msg_out(m: AIMessage) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "structured": m.structured, "mode": m.mode,
            "model": m.model, "created_at": m.created_at.isoformat()}


@router.get("/status")
def ai_status():
    eng = get_engine()
    return {"mode": eng.mode, "embedding_model": eng.embedding_model,
            "label": "Live AI (Gemini)" if eng.mode == "live" else "Demo mode – sample heuristics, not live AI"}


@router.get("/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AIConversation).where(AIConversation.user_id == user.id).order_by(AIConversation.updated_at.desc())).all()
    return [{"id": c.id, "title": c.title, "topic": c.topic, "language": c.language, "updated_at": c.updated_at.isoformat(),
             "message_count": len(c.messages)} for c in rows]


@router.get("/conversations/{cid}")
def get_conversation(cid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cv = _conv(db, user, cid)
    return {"id": cv.id, "title": cv.title, "topic": cv.topic, "language": cv.language, "messages": [_msg_out(m) for m in cv.messages]}


@router.delete("/conversations/{cid}", status_code=204)
def delete_conversation(cid: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_conv(db, user, cid))
    audit(db, user.id, "assistant.delete_conversation", "conversation", cid, meta=request_meta(request))
    db.commit()
    return Response(status_code=204)


@router.post("/ask", dependencies=[Depends(rate_limit("ai"))])
def ask(body: AskIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_ai_consent(user)
    if body.conversation_id:
        cv = _conv(db, user, body.conversation_id)
    else:
        cv = AIConversation(user_id=user.id, title=body.question.strip()[:80], language=body.language)
        db.add(cv)
        db.flush()
    history = [{"role": m.role, "content": m.content} for m in cv.messages]
    db.add(AIMessage(conversation_id=cv.id, role="user", content=body.question.strip()))

    topic, conf = classify(body.question + " " + " ".join(h["content"] for h in history if h["role"] == "user")[-1500:])
    query = body.question + " " + " ".join(h["content"] for h in history[-2:] if h["role"] == "user")
    context = retrieve(db, query, categories=[topic])
    res = get_engine().legal_answer(body.question, history, context, body.language)
    log_usage(db, user.id, "legal_assistant", res)

    answer, report = enforce_reference_integrity(res.output, {c["chunk_id"]: c["content"] for c in context}, body.language)
    by_id = {c["chunk_id"]: c for c in context}
    refs = []
    for r in answer.references:
        c = by_id[r.chunk_id]
        refs.append({
            "chunk_id": c["chunk_id"], "source_title": c["source_title"], "heading": c["heading"],
            "excerpt": c["content"][:420], "official_url": c["official_url"], "jurisdiction": c["jurisdiction"],
            "verification_status": c["verification_status"], "is_official_text": c["is_official_text"],
            "verified_at": c["verified_at"], "relevance": r.relevance,
            "requires_verification": c["verification_status"] != "verified_text",
        })
    lang = "ur" if body.language == "ur" else "en"
    structured = {
        **answer.model_dump(exclude={"references"}),
        "topic_label": TOPIC_LABEL[lang].get(answer.topic, answer.topic),
        "references": refs,
        "disclaimer": disclaimer(lang),
        "mode": res.mode,
        "guard_report": report,
        "retrieved_passages": len(context),
    }
    msg = AIMessage(conversation_id=cv.id, role="assistant", content=answer.summary, structured=structured, mode=res.mode, model=res.model)
    db.add(msg)
    cv.topic = answer.topic
    cv.language = body.language
    db.commit()
    db.refresh(msg)
    return {"conversation_id": cv.id, "message": _msg_out(msg)}
