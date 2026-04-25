from __future__ import annotations

from app.core.config import Settings
from app.services.deepseek import _http_failure_message


def test_agent_dotenv_deepseek_key_overrides_stale_process_env(monkeypatch, tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "DEEPSEEK_API_KEY=dotenv-key",
                "DEEPSEEK_BASE_URL=https://api.deepseek.com",
                "DEEPSEEK_MODEL=deepseek-v4-flash",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_API_KEY", "stale-process-key")

    loaded = Settings(_env_file=env_file)

    assert loaded.deepseek_api_key == "dotenv-key"


def test_deepseek_http_401_message_points_to_api_key_without_secret() -> None:
    message = _http_failure_message(401)

    assert "DEEPSEEK_API_KEY" in message
    assert "sk-" not in message


def test_deepseek_http_message_includes_provider_error() -> None:
    message = _http_failure_message(
        400,
        '{"error":{"message":"deepseek-reasoner does not support this tool_choice"}}',
    )

    assert "HTTP 400" in message
    assert "does not support this tool_choice" in message
