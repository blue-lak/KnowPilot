from fastapi.testclient import TestClient

from app.api import health as health_module
from app.main import app

client = TestClient(app)


def test_health_ok():
    """依赖都正常时，/health 返回 200 且两项都是 ok。"""
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"postgres": "ok", "redis": "ok"}


def test_health_degraded_when_redis_down(monkeypatch):
    """模拟 Redis 挂掉：不真停服务，用 monkeypatch 替换探测函数。"""

    async def fake_check_redis() -> str:
        return "error: TimeoutError"

    monkeypatch.setattr(health_module, "check_redis", fake_check_redis)

    resp = client.get("/health")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "error"
    assert body["checks"]["postgres"] == "ok"
    assert body["checks"]["redis"] == "error: TimeoutError"
