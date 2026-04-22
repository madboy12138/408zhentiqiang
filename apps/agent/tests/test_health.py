from fastapi.testclient import TestClient

from app.api.v1.health import _current_alembic_head
from app.main import app

client = TestClient(app)


def test_healthz() -> None:
    resp = client.get("/api/v1/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "kaoyan-agent"
    assert body["alembic"] == _current_alembic_head()
    assert body["executor"] in {"initialized", "uninitialized"}
    if body["executor"] == "initialized":
        assert isinstance(body["executor_queue_size"], int)
        assert isinstance(body["executor_active_threads"], int)
    else:
        assert body["executor_queue_size"] is None
        assert body["executor_active_threads"] is None
