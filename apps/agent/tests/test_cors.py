from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_stream_preflight_allows_sse_request_headers() -> None:
    client = TestClient(app)
    response = client.options(
        "/api/v1/threads/2f193a0c-ebc3-4eab-8224-c7cf302e94ee/stream",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,cache-control,last-event-id",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert "Cache-Control" in response.headers["access-control-allow-headers"]
