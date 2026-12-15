"""Embedding helpers.

`hash_embed` is a deterministic lexical embedding (hashed unigrams + bigrams)
used in demo mode and tests. It gives real, explainable keyword retrieval
without any external API. Live mode uses Gemini embeddings instead; the
`embedding_model` column keeps the two spaces separate.
"""
from __future__ import annotations

import hashlib
import math
import re

HASH_MODEL = "hash-bow-v1"
_TOKEN = re.compile(r"[\w؀-ۿ]+", re.UNICODE)
_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "was", "were", "be", "my",
    "i", "me", "it", "this", "that", "with", "by", "at", "from", "as", "has", "have", "had", "not", "can",
    "what", "do", "does", "how", "he", "she", "they", "we", "you", "your", "his", "her", "their", "our",
}


def tokenize(text: str) -> list[str]:
    toks = [t.lower() for t in _TOKEN.findall(text or "")]
    out = []
    for t in toks:
        if t in _STOP or len(t) < 2:
            continue
        # crude English stemming so "salaries"≈"salary", "terminated"≈"terminate"
        for suf in ("ies", "ing", "ed", "es", "s"):
            if t.isascii() and len(t) > 4 and t.endswith(suf):
                t = t[: -len(suf)] + ("y" if suf == "ies" else "")
                break
        out.append(t)
    return out


def hash_embed(text: str, dim: int = 768) -> list[float]:
    vec = [0.0] * dim
    toks = tokenize(text)
    feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    for f in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        idx = h % dim
        sign = 1.0 if (h >> 63) & 1 else -1.0
        vec[idx] += sign * (1.0 if "_" not in f else 0.5)
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)
