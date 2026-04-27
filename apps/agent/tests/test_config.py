from __future__ import annotations

from zhentiqiang_llm import AGENT_DEFAULT_TASK, load_llm_settings

from app.services.deepseek import _http_failure_message


def test_agent_dotenv_llm_key_overrides_stale_process_env(monkeypatch, tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LLM_AGENT_DEFAULT_API_KEY=dotenv-key",
                "LLM_AGENT_DEFAULT_BASE_URL=https://api.deepseek.com",
                "LLM_AGENT_DEFAULT_MODEL=deepseek-v4-flash",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("LLM_AGENT_DEFAULT_API_KEY", "stale-process-key")

    loaded = load_llm_settings(env_file=env_file, dotenv_overrides_env=True)

    assert loaded.task_config(AGENT_DEFAULT_TASK).api_key == "dotenv-key"


def test_legacy_deepseek_env_is_ignored(monkeypatch, tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DEEPSEEK_API_KEY=legacy-key\n", encoding="utf-8")
    monkeypatch.delenv("LLM_AGENT_DEFAULT_API_KEY", raising=False)

    loaded = load_llm_settings(env_file=env_file, dotenv_overrides_env=True)

    assert loaded.task_config(AGENT_DEFAULT_TASK).api_key == ""


def test_deepseek_http_401_message_points_to_api_key_without_secret() -> None:
    message = _http_failure_message(401)

    assert "LLM_AGENT_DEFAULT_API_KEY" in message
    assert "sk-" not in message


def test_deepseek_http_message_includes_provider_error() -> None:
    message = _http_failure_message(
        400,
        '{"error":{"message":"deepseek-reasoner does not support this tool_choice"}}',
    )

    assert "HTTP 400" in message
    assert "does not support this tool_choice" in message
