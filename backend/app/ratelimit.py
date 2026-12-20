"""Per-client rate limiting (in memory, sliding window).

Protects the Groq quota once a key is set: an abusive client cannot trigger unlimited analyses.
Two buckets: "heavy" (/v1/match, /v1/analyze) and "titles" (autocomplete). /v1/health is not limited.

Client identity is the socket address. Behind a reverse proxy (Render, Railway, Hugging Face Spaces) every request
comes from the proxy, so set TRUST_PROXY=1 to use the first X-Forwarded-For entry instead. Only do that when a
proxy you control sets the header, otherwise a client can fake it and dodge the limit.

State is per process: with several workers each has its own counters, so the effective limit is multiplied.
The identifier is never logged."""
import logging
import threading
import time
from collections import deque
from typing import Callable

from fastapi import Request

from .errors import ApiError

logger = logging.getLogger("ratelimit")
MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self, limit: int, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic, name: str = ""):
        self.limit, self.window_s, self._clock, self.name = limit, window_s, clock, name
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> float | None:
        """Records a hit. Returns None if allowed, else the seconds to wait before retrying."""
        if self.limit <= 0:                                   # 0 disables the limit
            return None
        now = self._clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                return max(1.0, self.window_s - (now - q[0]))
            q.append(now)
            if len(self._hits) > MAX_KEYS:
                self._prune(now)
            return None

    def _prune(self, now: float) -> None:
        for k in [k for k, q in self._hits.items() if not q or now - q[-1] >= self.window_s]:
            del self._hits[k]


def client_key(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        first = fwd.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def dependency(limiter: RateLimiter, trust_proxy: bool):
    async def _check(request: Request) -> None:
        wait = limiter.check(client_key(request, trust_proxy))
        if wait is not None:
            logger.warning("Rate limit hit on bucket '%s'", limiter.name)
            raise ApiError(429, "RATE_LIMITED", f"Too many requests. Please wait {int(wait + 0.999)} seconds and try again.",
                           headers={"Retry-After": str(int(wait + 0.999))})
    return _check
