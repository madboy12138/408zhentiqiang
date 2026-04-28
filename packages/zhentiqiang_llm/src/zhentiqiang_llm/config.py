from __future__ import annotations

import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Mapping


AGENT_DEFAULT_TASK = "agent.default"
AGENT_ROUTER_TASK = "agent.router"
AGENT_GENERATOR_TASK = "agent.generator"
AGENT_CONVERSATION_TASK = "agent.conversation"
AGENT_HARVEST_TASK = "agent.harvest"
API_RUBRIC_GENERATION_TASK = "api.rubric_generation"
API_SUBJECTIVE_GRADING_TASK = "api.subjective_grading"
API_SUBJECTIVE_OCR_TASK = "api.subjective_ocr"

TASK_ENV_PREFIXES: dict[str, str] = {
    AGENT_DEFAULT_TASK: "LLM_AGENT_DEFAULT",
    AGENT_ROUTER_TASK: "LLM_AGENT_ROUTER",
    AGENT_GENERATOR_TASK: "LLM_AGENT_GENERATOR",
    AGENT_CONVERSATION_TASK: "LLM_AGENT_CONVERSATION",
    AGENT_HARVEST_TASK: "LLM_AGENT_HARVEST",
    API_RUBRIC_GENERATION_TASK: "LLM_API_RUBRIC_GENERATION",
    API_SUBJECTIVE_GRADING_TASK: "LLM_API_SUBJECTIVE_GRADING",
    API_SUBJECTIVE_OCR_TASK: "LLM_API_SUBJECTIVE_OCR",
}


@dataclass(frozen=True)
class LLMTaskConfig:
    task: str
    api_key: str
    base_url: str
    model: str
    timeout_seconds: float
    connect_timeout_seconds: float
    trust_env: bool = True

    @property
    def api_key_env_name(self) -> str:
        return task_api_key_env_name(self.task)

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def with_model(self, model: str | None) -> "LLMTaskConfig":
        value = str(model or "").strip()
        if not value:
            return self
        return replace(self, model=value)

    def with_timeout(self, timeout_seconds: int | float | None) -> "LLMTaskConfig":
        if timeout_seconds is None:
            return self
        timeout = float(timeout_seconds)
        return replace(self, timeout_seconds=timeout)

    def to_safe_dict(self) -> dict:
        data = asdict(self)
        data["api_key"] = "<set>" if self.api_key.strip() else "<unset>"
        data["api_key_env_name"] = self.api_key_env_name
        return data


@dataclass(frozen=True)
class LLMSettings:
    tasks: dict[str, LLMTaskConfig]

    def task_config(self, task: str) -> LLMTaskConfig:
        if task not in self.tasks:
            raise KeyError(f"unknown LLM task: {task}")
        return self.tasks[task]

    def effective_task_config(self) -> dict[str, dict]:
        return {task: config.to_safe_dict() for task, config in sorted(self.tasks.items())}


def task_env_prefix(task: str) -> str:
    if task not in TASK_ENV_PREFIXES:
        raise KeyError(f"unknown LLM task: {task}")
    return TASK_ENV_PREFIXES[task]


def task_api_key_env_name(task: str) -> str:
    return f"{task_env_prefix(task)}_API_KEY"


def _default_task_configs() -> dict[str, LLMTaskConfig]:
    default_agent_model = "qwen/qwen-plus-2025-07-28"
    default_agent_base_url = "https://openrouter.ai/api/v1"
    return {
        AGENT_DEFAULT_TASK: LLMTaskConfig(
            task=AGENT_DEFAULT_TASK,
            api_key="",
            base_url=default_agent_base_url,
            model=default_agent_model,
            timeout_seconds=90,
            connect_timeout_seconds=10,
        ),
        AGENT_ROUTER_TASK: LLMTaskConfig(
            task=AGENT_ROUTER_TASK,
            api_key="",
            base_url=default_agent_base_url,
            model=default_agent_model,
            timeout_seconds=90,
            connect_timeout_seconds=10,
        ),
        AGENT_GENERATOR_TASK: LLMTaskConfig(
            task=AGENT_GENERATOR_TASK,
            api_key="",
            base_url=default_agent_base_url,
            model=default_agent_model,
            timeout_seconds=90,
            connect_timeout_seconds=10,
        ),
        AGENT_CONVERSATION_TASK: LLMTaskConfig(
            task=AGENT_CONVERSATION_TASK,
            api_key="",
            base_url=default_agent_base_url,
            model=default_agent_model,
            timeout_seconds=120,
            connect_timeout_seconds=10,
        ),
        AGENT_HARVEST_TASK: LLMTaskConfig(
            task=AGENT_HARVEST_TASK,
            api_key="",
            base_url=default_agent_base_url,
            model="qwen/qwen-max",
            timeout_seconds=90,
            connect_timeout_seconds=10,
        ),
        API_RUBRIC_GENERATION_TASK: LLMTaskConfig(
            task=API_RUBRIC_GENERATION_TASK,
            api_key="",
            base_url="https://openrouter.ai/api/v1",
            model="google/gemini-2.5-flash",
            timeout_seconds=90,
            connect_timeout_seconds=10,
        ),
        API_SUBJECTIVE_GRADING_TASK: LLMTaskConfig(
            task=API_SUBJECTIVE_GRADING_TASK,
            api_key="",
            base_url="https://api.deepseek.com",
            model="deepseek-reasoner",
            timeout_seconds=180,
            connect_timeout_seconds=10,
        ),
        API_SUBJECTIVE_OCR_TASK: LLMTaskConfig(
            task=API_SUBJECTIVE_OCR_TASK,
            api_key="",
            base_url="https://openrouter.ai/api/v1",
            model="google/gemini-2.5-flash",
            timeout_seconds=90,
            connect_timeout_seconds=10,
            trust_env=False,
        ),
    }


def _read_dotenv(path: Path | None) -> dict[str, str]:
    if path is None or not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def _parse_float(value: str, *, field_name: str) -> float:
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a number") from exc


def _parse_bool(value: str, *, field_name: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"{field_name} must be a boolean")


def _env_sources(env_file: str | Path | None, *, dotenv_overrides_env: bool) -> dict[str, str]:
    dotenv = _read_dotenv(Path(env_file) if env_file is not None else None)
    environ = {key: str(value) for key, value in os.environ.items()}
    if dotenv_overrides_env:
        return {**environ, **dotenv}
    return {**dotenv, **environ}


def _apply_task_env(config: LLMTaskConfig, source: Mapping[str, str]) -> LLMTaskConfig:
    prefix = task_env_prefix(config.task)
    values = {
        "api_key": source.get(f"{prefix}_API_KEY"),
        "base_url": source.get(f"{prefix}_BASE_URL"),
        "model": source.get(f"{prefix}_MODEL"),
        "timeout_seconds": source.get(f"{prefix}_TIMEOUT_SECONDS"),
        "connect_timeout_seconds": source.get(f"{prefix}_CONNECT_TIMEOUT_SECONDS"),
        "trust_env": source.get(f"{prefix}_TRUST_ENV"),
    }
    next_config = config
    if values["api_key"] is not None:
        next_config = replace(next_config, api_key=str(values["api_key"]).strip())
    if values["base_url"] is not None:
        next_config = replace(next_config, base_url=str(values["base_url"]).strip().rstrip("/"))
    if values["model"] is not None:
        next_config = replace(next_config, model=str(values["model"]).strip())
    if values["timeout_seconds"] is not None:
        next_config = replace(
            next_config,
            timeout_seconds=_parse_float(str(values["timeout_seconds"]), field_name=f"{prefix}_TIMEOUT_SECONDS"),
        )
    if values["connect_timeout_seconds"] is not None:
        next_config = replace(
            next_config,
            connect_timeout_seconds=_parse_float(
                str(values["connect_timeout_seconds"]),
                field_name=f"{prefix}_CONNECT_TIMEOUT_SECONDS",
            ),
        )
    if values["trust_env"] is not None:
        next_config = replace(
            next_config,
            trust_env=_parse_bool(str(values["trust_env"]), field_name=f"{prefix}_TRUST_ENV"),
        )
    return next_config


def _apply_agent_default_fallbacks(tasks: dict[str, LLMTaskConfig]) -> dict[str, LLMTaskConfig]:
    default_config = tasks.get(AGENT_DEFAULT_TASK)
    harvest_config = tasks.get(AGENT_HARVEST_TASK)
    if default_config is not None and harvest_config is not None and not harvest_config.api_key.strip():
        tasks[AGENT_HARVEST_TASK] = replace(
            harvest_config,
            api_key=default_config.api_key,
            base_url=default_config.base_url,
        )
    return tasks


def load_llm_settings(
    *,
    env_file: str | Path | None = None,
    dotenv_overrides_env: bool = False,
) -> LLMSettings:
    source = _env_sources(env_file, dotenv_overrides_env=dotenv_overrides_env)
    tasks = {
        task: _apply_task_env(config, source)
        for task, config in _default_task_configs().items()
    }
    tasks = _apply_agent_default_fallbacks(tasks)
    return LLMSettings(tasks=tasks)
