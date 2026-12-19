import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request, status

from app.core.config import get_settings
from app.core.errors import AppError


class InMemoryRateLimiter:
    """Sliding-window rate limiter suitable for single-instance dev/fallback.

    In multi-replica production deployments, enforce shared limits in Redis
    or at the API gateway layer.
    """

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise AppError(
                    code="rate_limited",
                    message="Too many requests. Please wait before retrying.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()


def enforce_rate_limit(request: Request, scope: str = "api") -> None:
    settings = get_settings()
    limit = settings.auth_rate_limit_per_minute if scope == "auth" else settings.rate_limit_per_minute
    client_host = request.client.host if request.client else "unknown"
    rate_limiter.check(key=f"{scope}:{client_host}", limit=limit)
