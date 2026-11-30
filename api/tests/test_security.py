"""Public-server protection: headers, body size, rate limits, public mode."""
import importlib
import os

from fastapi.testclient import TestClient

from api import security
from api.main import app

client = TestClient(app)


def test_security_headers_on_api_and_pages():
    for path in ("/api/health", "/api/nope"):
        r = client.get(path)
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
        assert r.headers["Referrer-Policy"] == "no-referrer"


def test_large_bodies_are_refused():
    big = {"tool": "selftest", "params": {"seconds": 0}, "pad": "x" * (security.MAX_BODY + 10)}
    assert client.post("/api/jobs", json=big).status_code == 413


def test_job_rate_limit(monkeypatch):
    monkeypatch.setenv("QUOMMS_JOB_RATE_PER_MIN", "2")
    security.limiter.hits.clear()
    codes = [client.post("/api/jobs", json={"tool": "selftest", "params": {"seconds": 0, "lines": 0}}).status_code for _ in range(4)]
    assert codes[:2] == [202, 202] and codes[2:] == [429, 429]
    security.limiter.hits.clear()


def test_general_rate_limit(monkeypatch):
    monkeypatch.setenv("QUOMMS_RATE_PER_MIN", "5")
    security.limiter.hits.clear()
    codes = [client.get("/api/health").status_code for _ in range(7)]
    assert codes.count(200) == 5 and codes[-1] == 429
    security.limiter.hits.clear()


def test_limiter_window_slides():
    lim = security.RateLimiter()
    assert all(lim.allow("c", 3, now=t) for t in (0, 1, 2))
    assert not lim.allow("c", 3, now=30)
    assert lim.allow("c", 3, now=61.5)


def test_public_mode_hides_api_docs(monkeypatch):
    import api.main as m
    assert client.get("/api/docs").status_code == 200          # dev mode
    monkeypatch.setenv("QUOMMS_PUBLIC", "1")
    pub = importlib.reload(m)
    c = TestClient(pub.app)
    assert c.get("/api/docs").status_code == 404 and c.get("/api/openapi.json").status_code == 404
    assert c.get("/api/health").status_code == 200
    monkeypatch.delenv("QUOMMS_PUBLIC")
    importlib.reload(m)
