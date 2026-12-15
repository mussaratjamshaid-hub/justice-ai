"""Small in-process sliding-window rate limiter.

Good enough for a single API container. For horizontal scaling swap the
storage for Redis (same interface).
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window: int) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(bucket: str):
    def dependency(request: Request) -> None:
        settings = get_settings()
        limit = settings.RATE_LIMIT_AI if bucket == "ai" else settings.RATE_LIMIT_AUTH
        key = f"{bucket}:{client_ip(request)}"
        if not limiter.hit(key, limit, settings.RATE_LIMIT_WINDOW_SECONDS):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
                headers={"Retry-After": str(settings.RATE_LIMIT_WINDOW_SECONDS)},
            )

    return dependency
