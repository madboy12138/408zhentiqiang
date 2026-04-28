from __future__ import annotations

import sys
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT / "src"))

from zhentiqiang_llm.config import (  # noqa: E402
    AGENT_DEFAULT_TASK,
    AGENT_HARVEST_TASK,
    load_llm_settings,
)


def test_harvest_task_falls_back_to_agent_default_key_and_base_url(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "LLM_AGENT_DEFAULT_API_KEY=default-key",
                "LLM_AGENT_DEFAULT_BASE_URL=https://default.example/v1",
                "LLM_AGENT_HARVEST_API_KEY=",
                "LLM_AGENT_HARVEST_BASE_URL=https://harvest.example/v1",
                "LLM_AGENT_HARVEST_MODEL=qwen/qwen-max",
            ]
        ),
        encoding="utf-8",
    )

    loaded = load_llm_settings(env_file=env_file, dotenv_overrides_env=True)
    default_config = loaded.task_config(AGENT_DEFAULT_TASK)
    harvest_config = loaded.task_config(AGENT_HARVEST_TASK)
    effective = loaded.effective_task_config()

    assert harvest_config.api_key == default_config.api_key == "default-key"
    assert harvest_config.base_url == default_config.base_url == "https://default.example/v1"
    assert harvest_config.model == "qwen/qwen-max"
    assert effective[AGENT_HARVEST_TASK]["api_key"] == "<set>"
    assert effective[AGENT_HARVEST_TASK]["base_url"] == "https://default.example/v1"
