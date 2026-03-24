from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "408 Backend API"
    env: str = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
    secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14
    database_url: str = "sqlite:///./backend.db"
    upload_root: str = "uploads"
    avatar_upload_dir: str = "avatars"
    avatar_upload_max_bytes: int = 2 * 1024 * 1024
    question_asset_upload_max_bytes: int = 5 * 1024 * 1024
    admin_seed_enabled: bool = True
    admin_seed_account: str = "admin"
    admin_seed_password: str = "admin123456"
    admin_seed_name: str = "题库管理员"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
