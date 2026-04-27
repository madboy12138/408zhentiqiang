from pathlib import Path
from datetime import date

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


AGENT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[4]
API_ENV_FILE = REPO_ROOT / "apps" / "api" / ".env"


def _read_dotenv_value(path: Path, key: str) -> str:
    if not path.exists():
        return ""

    prefix = f"{key}="
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or not line.startswith(prefix):
            continue
        value = line[len(prefix) :].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        return value
    return ""


DEFAULT_DATABASE_URL = (
    _read_dotenv_value(API_ENV_FILE, "DATABASE_URL")
    or "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang"
)
DEFAULT_SECRET_KEY = _read_dotenv_value(API_ENV_FILE, "SECRET_KEY") or "change-this-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(AGENT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    app_name: str = "kaoyan-agent"
    env: str = "dev"
    debug: bool | str = True

    database_url: str = DEFAULT_DATABASE_URL
    database_schema: str = "kaoyan_agent"
    langgraph_checkpoint_schema: str = "langgraph_checkpoints"
    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_connect_timeout_seconds: float = 1.0
    redis_socket_timeout_seconds: float = 1.0
    immersion_lock_ttl_seconds: int = 7200
    scheduler_enabled: bool | str = True
    scheduler_timezone: str = "Asia/Shanghai"
    # v2 home runtime 默认上线：onboarding 完成后的 home thread 走 LangGraph + 新 Generators；
    # onboarding 阶段路由仍走旧 run_onboarding_turn 守卫。可通过 AGENT_RUNTIME_V2_ENABLED=false
    # 临时回退。详见 docs/kaoyan-agent/implementation/cutover_plan.md。
    agent_runtime_v2_enabled: bool | str = True
    scheduler_wrong_book_batch_size: int = 200
    scheduler_wrong_book_sleep_seconds: float = 0.0
    proactive_scan_interval_seconds: int = 300
    proactive_cooldown_seconds: int = 86400
    proactive_silence_hours: int = 24
    proactive_weak_point_threshold: float = 0.45
    proactive_weak_point_min_count: int = 3

    secret_key: str = DEFAULT_SECRET_KEY
    jwt_algorithm: str = "HS256"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_router_model: str = "deepseek-v4-flash"
    deepseek_generator_model: str = "deepseek-v4-pro"
    deepseek_conversation_model: str = "deepseek-v4-pro"
    deepseek_connect_timeout_seconds: int = 10
    llm_plan_timeout_seconds: int = 90
    llm_plan_max_retries: int = 1
    llm_plan_prompt_version: str = "1.0"
    onboarding_dialog_llm_timeout_seconds: int = 25
    default_exam_date: date = date(2026, 12, 19)
    default_daily_minutes_weekday: int = 60
    default_daily_minutes_weekend: int = 120
    default_study_phase: str = "first_pass"

    cors_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:1420",
        "http://localhost:5173",
        "tauri://localhost",
    ]
    sse_heartbeat_seconds: int = 15
    sse_poll_interval_seconds: float = 0.15
    idempotency_ttl_seconds: int = 300
    practice_questions_per_session: int = 10
    practice_default_mode: str = "study"
    practice_recent_exclude_days: int = 7
    review_questions_per_session: int = 10
    review_default_mode: str = "study"
    review_intervals_days: list[int] = [1, 2, 4, 7, 15]
    review_mastered_threshold: int = 2
    review_mastery_skip_threshold: float = 0.9
    agent_force_action_error: str = ""
    inline_max_turns_window: int = 10
    inline_stream_flush_interval_ms: int = 40
    inline_stream_flush_min_chars: int = 4
    inline_llm_timeout_seconds: int = 120
    inline_llm_stream_idle_seconds: int = 45
    inline_context_stem_max_chars: int = 500
    inline_context_analysis_max_chars: int = 500
    agent_force_inline_stream_error: bool | str = False
    retrospective_llm_timeout_seconds: int = 60
    retrospective_mastery_top_k: int = 3
    retrospective_rolled_count_max: int = 3
    retrospective_next_day_plan_task_count_min: int = 3
    retrospective_next_day_plan_task_count_max: int = 8
    tool_calling_max_rounds: int = 3
    tool_execution_timeout_seconds: int = 8
    tool_arguments_max_chars: int = 4000
    tool_result_max_chars: int = 8000
    ad_hoc_intent_confidence_threshold: float = 0.7
    concept_explanation_min_segments: int = 3
    concept_explanation_max_segments: int = 5
    concept_explanation_segment_max_chars: int = 200
    concept_explanation_llm_timeout_seconds: int = 30
    concept_explanation_tool_timeout_seconds: int = 35
    classify_intent_llm_timeout_seconds: int = 25
    classify_intent_tool_timeout_seconds: int = 30
    tool_db_statement_timeout_ms: int = 7500
    tool_http_read_timeout_seconds: int = 7

    @field_validator("review_intervals_days", mode="before")
    @classmethod
    def _parse_review_intervals_days(cls, value):
        if isinstance(value, str):
            parts = [part.strip() for part in value.split(",")]
            if not any(parts):
                raise ValueError("review_intervals_days 不能为空")
            return [int(part) for part in parts if part]
        if isinstance(value, (list, tuple)):
            return [int(part) for part in value]
        return value


settings = Settings()


def effective_deepseek_model_config() -> dict[str, str]:
    return {
        "deepseek_model": settings.deepseek_model,
        "deepseek_router_model": settings.deepseek_router_model,
        "deepseek_generator_model": settings.deepseek_generator_model,
        "deepseek_conversation_model": settings.deepseek_conversation_model,
    }
