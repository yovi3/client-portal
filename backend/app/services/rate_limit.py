"""Lightweight thread-safe sliding-window rate limiter for auth endpoints."""
import math
import threading
import time
from collections import deque
from fastapi import Request


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def _prune(self, bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def retry_after(self, key: str, limit: int, window_seconds: int) -> int:
        """Return seconds until next allowed attempt (0 if currently allowed)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits.get(key)
            if not bucket:
                return 0
            self._prune(bucket, cutoff)
            if not bucket:
                self._hits.pop(key, None)
                return 0
            if len(bucket) < limit:
                return 0
            return max(1, math.ceil(bucket[0] + window_seconds - now))

    def record(self, key: str, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            self._prune(bucket, cutoff)
            bucket.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = SlidingWindowLimiter()
refresh_limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"
