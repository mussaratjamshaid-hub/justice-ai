"""Backend-facing AI service: engine singleton, RAG retrieval and usage logging."""
from __future__ import annotations

import logging
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_engine.embeddings import cosine
from ai_engine.engine import AIEngine, AIResult
from app.core.config import get_settings
from app.models import AIUsageLog, LegalChunk, LegalSource, OfficialPortal

log = logging.getLogger("justice_ai.ai")


@lru_cache
def get_engine() -> AIEngine:
    s = get_settings()
    return AIEngine(s.GEMINI_API_KEY, s.GEMINI_MODEL, s.GEMINI_EMBED_MODEL, s.EMBED_DIM, s.AI_TIMEOUT_SECONDS)


def log_usage(db: Session, user_id: int | None, feature: str, result: AIResult) -> None:
    db.add(
        AIUsageLog(
            user_id=user_id,
            feature=feature,
            mode=result.mode,
            model=result.model,
            prompt_name=result.prompt_name,
            prompt_version=result.prompt_version,
            latency_ms=result.latency_ms,
            success=result.error is None,
            error=result.error,
        )
    )


# ------------------------------------------------------------------ RAG
def index_source(db: Session, source: LegalSource) -> int:
    """(Re)compute embeddings for all chunks of a source with the active embedding model."""
    engine = get_engine()
    chunks = list(source.chunks)
    if not chunks:
        return 0
    texts = [f"{source.title}\n{c.heading or ''}\n{c.content}" for c in chunks]
    vectors = engine.embed_documents(texts)
    for c, v in zip(chunks, vectors):
        c.embedding = v
        c.embedding_model = engine.embedding_model
    return len(chunks)


def reindex_all(db: Session) -> int:
    n = 0
    for src in db.scalars(select(LegalSource)).all():
        n += index_source(db, src)
    db.commit()
    return n


def retrieve(db: Session, query: str, k: int | None = None, categories: list[str] | None = None) -> list[dict]:
    """Top-k passages from active sources embedded with the current model.

    Uses pgvector's cosine-distance operator on PostgreSQL when enabled,
    otherwise computes cosine similarity in Python (fine for a curated corpus).
    """
    s = get_settings()
    engine = get_engine()
    k = k or s.RAG_TOP_K
    qv = engine.embed_query(query)
    model = engine.embedding_model

    base = (
        select(LegalChunk, LegalSource)
        .join(LegalSource, LegalChunk.source_id == LegalSource.id)
        .where(LegalSource.is_active.is_(True), LegalChunk.embedding_model == model)
    )
    rows: list[tuple[LegalChunk, LegalSource, float]] = []
    if db.bind.dialect.name == "postgresql" and s.USE_PGVECTOR:
        dist = LegalChunk.embedding.cosine_distance(qv)  # type: ignore[attr-defined]
        for chunk, src, d in db.execute(base.add_columns(dist.label("d")).order_by("d").limit(k * 3)).all():
            rows.append((chunk, src, 1 - float(d)))
    else:
        for chunk, src in db.execute(base).all():
            rows.append((chunk, src, cosine(qv, chunk.embedding or [])))

    if categories:  # small boost for sources tagged with the detected topic
        rows = [(c, src, sc + (0.15 if set(categories) & set(src.categories or []) else 0)) for c, src, sc in rows]
    rows.sort(key=lambda r: r[2], reverse=True)
    out = []
    for chunk, src, score in rows[:k]:
        out.append(
            {
                "chunk_id": chunk.id,
                "source_id": src.id,
                "source_title": src.title,
                "heading": chunk.heading,
                "content": chunk.content,
                "official_url": src.official_url,
                "verification_status": src.verification_status,
                "is_official_text": chunk.is_official_text,
                "verified_at": src.verified_at.isoformat() if src.verified_at else None,
                "jurisdiction": src.jurisdiction,
                "score": round(score, 4),
                "category_match": bool(categories and set(categories) & set(src.categories or [])),
            }
        )
    return out


def portal_catalog(db: Session) -> list[dict]:
    return [
        {"slug": p.slug, "name": p.name, "categories": p.categories or []}
        for p in db.scalars(select(OfficialPortal).where(OfficialPortal.is_active.is_(True))).all()
    ]
