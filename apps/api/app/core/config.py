from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "zhentiqiang Backend API"
    env: str = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = (
        "http://127.0.0.1:5173,"
        "http://127.0.0.1:5174"
    )
    secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14
    exam_stream_token_expire_minutes: int = 15
    exam_stream_ping_seconds: int = 15
    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang"
    upload_root: str = "uploads"
    avatar_upload_dir: str = "avatars"
    avatar_upload_max_bytes: int = 2 * 1024 * 1024
    exam_subjective_upload_dir: str = "exam-subjective-answers"
    exam_subjective_upload_max_bytes: int = 5 * 1024 * 1024
    question_asset_upload_max_bytes: int = 5 * 1024 * 1024
    user_note_upload_dir: str = "user-notes"
    user_note_upload_max_bytes: int = 5 * 1024 * 1024
    exam_config_path: str = str(Path(__file__).resolve().parents[4] / "config" / "exams" / "core.json")
    syllabus_config_path: str = str(Path(__file__).resolve().parents[4] / "config" / "question-bank" / "syllabus.json")
    question_taxonomy_path: str = str(Path(__file__).resolve().parents[4] / "config" / "domain" / "question_taxonomy.json")
    rubric_contract_path: str = str(Path(__file__).resolve().parents[4] / "config" / "domain" / "rubric_contract.json")
    question_content_root: str = str(Path(__file__).resolve().parents[4] / "content" / "questions")
    guide_content_root: str = str(Path(__file__).resolve().parents[4] / "content" / "guides")
    question_asset_root: str = str(Path(__file__).resolve().parents[4] / "assets" / "question-assets")
    guide_asset_root: str = str(Path(__file__).resolve().parents[4] / "assets" / "guide-assets")
    rubric_generation_api_key: str = ""
    rubric_generation_base_url: str = "https://openrouter.ai/api/v1"
    rubric_generation_model: str = "google/gemini-2.5-flash"
    rubric_generation_timeout_seconds: int = 90
    subjective_grading_api_key: str = ""
    subjective_grading_base_url: str = "https://api.deepseek.com"
    subjective_grading_model: str = "deepseek-reasoner"
    subjective_grading_timeout_seconds: int = 180
    subjective_ocr_api_key: str = ""
    subjective_ocr_base_url: str = "https://openrouter.ai/api/v1"
    subjective_ocr_model: str = "google/gemini-2.5-flash"
    subjective_ocr_timeout_seconds: int = 90
    admin_seed_enabled: bool = True
    admin_seed_account: str = "admin"
    admin_seed_password: str = "admin123456"
    admin_seed_name: str = "题库管理员"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
