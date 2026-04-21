from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "kaoyan-agent"
    env: str = "dev"
    debug: bool | str = True

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/zhentiqiang"
    database_schema: str = "kaoyan_agent"

    secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    cors_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:1420",
        "http://localhost:5173",
        "tauri://localhost",
    ]
    sse_heartbeat_seconds: int = 15


settings = Settings()
