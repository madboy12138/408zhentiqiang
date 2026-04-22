from __future__ import annotations

from app.services import deepseek


def test_json_completion_read_timeout_uses_request_budget() -> None:
    timeout = deepseek._json_http_timeout(25)

    assert timeout.connect == 10.0
    assert timeout.read == 25.0
    assert timeout.write == 2.0
    assert timeout.pool == 1.0
