from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware.rate_limit import MemoryEfficientRateLimiter, RateLimitMiddleware


def test_limiter_allows_within_limit_and_blocks_excess():
    limiter = MemoryEfficientRateLimiter()
    assert limiter.is_allowed("1.2.3.4", "/cases", limit=2, window=60) is True
    assert limiter.is_allowed("1.2.3.4", "/cases", limit=2, window=60) is True
    assert limiter.is_allowed("1.2.3.4", "/cases", limit=2, window=60) is False
    # Separate IP has independent quota
    assert limiter.is_allowed("5.6.7.8", "/cases", limit=2, window=60) is True


def test_limiter_resets_after_window(monkeypatch):
    limiter = MemoryEfficientRateLimiter()
    now = [1000]
    monkeypatch.setattr("app.middleware.rate_limit.time.time", lambda: now[0])

    assert limiter.is_allowed("1.2.3.4", "/cases", limit=1, window=60) is True
    assert limiter.is_allowed("1.2.3.4", "/cases", limit=1, window=60) is False

    now[0] = 1061
    assert limiter.is_allowed("1.2.3.4", "/cases", limit=1, window=60) is True


def test_middleware_bypasses_health_endpoint():
    test_app = FastAPI()
    test_app.add_middleware(RateLimitMiddleware, default_limit=1, default_window=60)

    @test_app.get("/health")
    def health():
        return {"status": "ok"}

    client = TestClient(test_app)
    for _ in range(5):
        assert client.get("/health").status_code == 200


def test_middleware_returns_429_when_limit_exceeded():
    test_app = FastAPI()
    test_app.add_middleware(RateLimitMiddleware, default_limit=2, default_window=60)

    @test_app.get("/items")
    def items():
        return {"ok": True}

    client = TestClient(test_app)
    assert client.get("/items", headers={"X-Forwarded-For": "9.9.9.9"}).status_code == 200
    assert client.get("/items", headers={"X-Forwarded-For": "9.9.9.9"}).status_code == 200
    resp = client.get("/items", headers={"X-Forwarded-For": "9.9.9.9"})
    assert resp.status_code == 429
    assert resp.json()["detail"] == "Too many requests. Please slow down."
