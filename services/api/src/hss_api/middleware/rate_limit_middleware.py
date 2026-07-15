"""Rate-limit Starlette middleware wrapping RateLimiterPort."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from hss_api.middleware.rate_limit import RateLimitExceeded, RateLimiterPort


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, limiter: RateLimiterPort) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._limiter = limiter

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Health probes should not consume the user budget.
        if request.url.path.startswith("/health/"):
            return await call_next(request)
        client = request.client.host if request.client else "unknown"
        key = f"{client}:{request.url.path}"
        try:
            self._limiter.check(key)
        except RateLimitExceeded as exc:
            return JSONResponse(
                status_code=429,
                content={"detail": "rate_limit_exceeded"},
                headers={"Retry-After": str(max(1, int(exc.retry_after_seconds)))},
            )
        return await call_next(request)
