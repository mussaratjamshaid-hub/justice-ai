"""AIEngine facade: one interface, two backends (live Gemini / labelled demo).

Every call returns an `AIResult` carrying the validated output and the mode
that produced it ("live", "demo" or "demo_fallback"), so the backend can store
and display provenance.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from .client import GeminiClient, GeminiError
from .demo import DemoEngine
from .embeddings import HASH_MODEL, hash_embed
from .prompts import CASE_PREPARATION, COMPLAINT_ANALYSIS, DOCUMENT_ANALYSIS, LEGAL_ASSISTANT, TIMELINE_EXTRACTION
from .schemas import CasePreparation, ComplaintAnalysis, DocumentAnalysis, LegalAnswer, TimelineExtraction

log = logging.getLogger("justice_ai.engine")


@dataclass
class AIResult:
    output: Any
    mode: str
    model: str
    prompt_name: str
    prompt_version: str
    latency_ms: int
    error: str | None = None
    meta: dict = field(default_factory=dict)


class AIEngine:
    def __init__(self, api_key: str | None, model: str, embed_model: str, embed_dim: int, timeout_s: int = 60):
        self.embed_dim = embed_dim
        self.demo = DemoEngine()
        self.live: GeminiClient | None = None
        if api_key:
            try:
                self.live = GeminiClient(api_key, model, embed_model, embed_dim, timeout_s)
            except Exception as exc:  # SDK missing / bad config
                log.error("Gemini client unavailable, falling back to demo mode: %s", exc)

    # ------------------------------------------------------------ status
    @property
    def mode(self) -> str:
        return "live" if self.live else "demo"

    @property
    def embedding_model(self) -> str:
        return self.live.embed_model if self.live else HASH_MODEL

    # ------------------------------------------------------------ embeddings
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self.live:
            out: list[list[float]] = []
            for i in range(0, len(texts), 64):
                out.extend(self.live.embed(texts[i : i + 64], "RETRIEVAL_DOCUMENT"))
            return out
        return [hash_embed(t, self.embed_dim) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        if self.live:
            return self.live.embed([text], "RETRIEVAL_QUERY")[0]
        return hash_embed(text, self.embed_dim)

    # ------------------------------------------------------------ generation
    def _run(self, prompt, schema, language: str, demo_fn, **fmt) -> AIResult:
        t0 = time.perf_counter()
        if self.live:
            system, user = prompt.render(language, **fmt)
            try:
                out = self.live.generate_structured(system, user, schema)
                return AIResult(out, "live", self.live.model, prompt.name, prompt.version, int((time.perf_counter() - t0) * 1000))
            except GeminiError as exc:
                log.warning("live generation failed (%s); using labelled demo fallback", exc)
                out = demo_fn()
                return AIResult(out, "demo_fallback", self.demo.model_name, prompt.name, prompt.version,
                                int((time.perf_counter() - t0) * 1000), error=str(exc)[:480])
        out = demo_fn()
        return AIResult(out, "demo", self.demo.model_name, prompt.name, prompt.version, int((time.perf_counter() - t0) * 1000))

    def legal_answer(self, question: str, history: list[dict], context: list[dict], language: str) -> AIResult:
        hist = "\n".join(f"{m['role'].upper()}: {m['content'][:1200]}" for m in history[-8:]) or "(none)"
        ctx = json.dumps(
            [{"chunk_id": c["chunk_id"], "source": c["source_title"], "verification_status": c["verification_status"], "text": c["content"][:1800]} for c in context],
            ensure_ascii=False,
        )
        return self._run(
            LEGAL_ASSISTANT, LegalAnswer, language,
            lambda: self.demo.legal_answer(question, hist, context, language),
            context=ctx, history=hist, question=question,
        )

    def complaint_analysis(self, *, title: str, description: str, category: str | None, incident_date: str | None,
                           location: str | None, party: str | None, portals: list[dict], language: str) -> AIResult:
        portal_txt = "\n".join(f"- {p['slug']}: {p['name']} (categories: {', '.join(p['categories'])})" for p in portals)
        return self._run(
            COMPLAINT_ANALYSIS, ComplaintAnalysis, language,
            lambda: self.demo.complaint_analysis(title=title, description=description, category=category, portals=portals),
            portals=portal_txt, title=title, category=category or "not chosen", incident_date=incident_date or "not given",
            location=location or "not given", party=party or "not given", description=description,
        )

    def case_preparation(self, situation: str, documents: list[dict], language: str) -> AIResult:
        docs = "\n".join(f"- {d['name']}: {d.get('summary', '')[:300]}" for d in documents) or "(none)"
        return self._run(CASE_PREPARATION, CasePreparation, language,
                         lambda: self.demo.case_preparation(situation, documents, language),
                         situation=situation, documents=docs)

    def document_analysis(self, text: str, filename: str, language: str) -> AIResult:
        return self._run(DOCUMENT_ANALYSIS, DocumentAnalysis, language,
                         lambda: self.demo.document_analysis(text, filename, language),
                         text=text[:60000], filename=filename)

    def timeline(self, material: str, language: str) -> AIResult:
        return self._run(TIMELINE_EXTRACTION, TimelineExtraction, language,
                         lambda: self.demo.timeline(material, language), material=material[:60000])
