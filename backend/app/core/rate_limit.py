"""Small fixed-window rate limiter used as a FastAPI dependency.

It is in-process: each API worker keeps its own counters. That is adequate for a single-server
deployment; behind several workers/hosts put a shared limiter (e.g. at the reverse proxy or Redis).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import RateLimited


class FixedWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window: int) -> bool:
        now = time.monotonic()
        with self._lock:
            start, count = self._hits.get(key, (now, 0))
            if now - start >= window:
                start, count = now, 0
            count += 1
            self._hits[key] = (start, count)
            if len(self._hits) > 50_000:  # bound memory
                self._hits = {k: v for k, v in self._hits.items() if now - v[0] < window}
            return count <= limit

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = FixedWindowLimiter()


def _parse(spec: str) -> tuple[int, int]:
    limit, window = spec.split("/")
    return int(limit), int(window)


def rate_limit(scope: str, setting_name: str) -> Callable[[Request], None]:
    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        limit, window = _parse(getattr(settings, setting_name))
        client = request.client.host if request.client else "unknown"
        if not limiter.hit(f"{scope}:{client}", limit, window):
            raise RateLimited(details={"retry_after_seconds": window})

    return dependency
