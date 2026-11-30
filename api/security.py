"""Protection for the public server (the team PC behind a Cloudflare tunnel).

What reaches the API from the internet is filtered here before any route runs:
  * request bodies above MAX_BODY bytes are refused (the largest real request, a job
    with its parameters, is well under 2 kB);
  * per-client rate limits, a general one for every /api request and a tighter one for
    starting or cancelling jobs;
  * security headers on every response (no framing, no MIME sniffing, a strict
    Content-Security-Policy, no referrer).
Job parameters themselves are validated by api/tools.py (numbers within limits only,
unknown keys refused) and tools run without a shell, so no visitor text reaches a command
line. There are no file uploads.

Environment:
  QUOMMS_RATE_PER_MIN       requests per minute per client to /api (default 240)
  QUOMMS_JOB_RATE_PER_MIN   job submissions and cancels per minute per client (default 12)
  QUOMMS_MAX_BODY           request body limit in bytes (default 32768)
"""
import os
import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

MAX_BODY = int(os.environ.get("QUOMMS_MAX_BODY", "32768"))

CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",   # React style attributes
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "object-src 'none'",
])
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}


class RateLimiter:
    """Sliding one-minute window per (client, bucket)."""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key, limit: int, now: float = None) -> bool:
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            if len(self.hits) > 50_000:          # forget idle clients
                for k in [k for k, v in self.hits.items() if not v or now - v[-1] > 60][:10_000]:
                    del self.hits[k]
            return True


limiter = RateLimiter()


class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, client_of):
        super().__init__(app)
        self.client_of = client_of

    async def dispatch(self, request, call_next):
        path = request.url.path
        if path.startswith("/api"):
            size = request.headers.get("content-length")
            if size is not None and (not size.isdigit() or int(size) > MAX_BODY):
                return self._headers(JSONResponse({"detail": "request too large"}, status_code=413))
            if request.method in ("POST", "PUT", "PATCH") and size is None:
                body = await request.body()        # chunked upload: measure it
                if len(body) > MAX_BODY:
                    return self._headers(JSONResponse({"detail": "request too large"}, status_code=413))
            client = self.client_of(request)
            if not limiter.allow((client, "api"), int(os.environ.get("QUOMMS_RATE_PER_MIN", "240"))):
                return self._headers(JSONResponse({"detail": "too many requests, slow down"}, status_code=429,
                                                  headers={"Retry-After": "30"}))
            if path.startswith("/api/jobs") and request.method in ("POST", "DELETE"):
                if not limiter.allow((client, "jobs"), int(os.environ.get("QUOMMS_JOB_RATE_PER_MIN", "12"))):
                    return self._headers(JSONResponse({"detail": "too many runs started, wait a minute"},
                                                      status_code=429, headers={"Retry-After": "60"}))
        return self._headers(await call_next(request))

    @staticmethod
    def _headers(response):
        for k, v in HEADERS.items():
            response.headers.setdefault(k, v)
        return response
