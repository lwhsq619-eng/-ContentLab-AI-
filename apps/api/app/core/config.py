from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    debug: bool = True
    postgres_db: str = "ai_studio"
    postgres_user: str = "ai_studio"
    postgres_password: SecretStr = SecretStr("ai_studio_dev")
    database_url: str = "postgresql+psycopg://ai_studio:ai_studio_dev@localhost:5432/ai_studio"
    redis_url: str = "redis://localhost:6379/0"
    task_run_inline: bool = False
    session_ttl_hours: int = Field(default=168, gt=0, le=720)
    session_cookie_secure: bool = False
    secret_key: SecretStr = SecretStr("replace-with-a-random-secret-key")
    frontend_origin: str = "http://localhost:3000"
    api_internal_url: str = "http://127.0.0.1:8000"
    session_cookie_name: str = "ai_studio_session"

    llm_provider: str = "mock"
    deepseek_api_key: SecretStr = SecretStr("")
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    multimodal_provider: str = "mock"
    dashscope_api_key: SecretStr = SecretStr("")
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_region: str = "cn-beijing"
    dashscope_llm_model: str = "qwen-plus"
    dashscope_vl_model: str = "qwen3-vl-plus"
    provider_timeout_seconds: int = Field(default=120, ge=5, le=600)

    digital_human_provider: str = "mock"
    runninghub_api_key: SecretStr = SecretStr("")
    runninghub_base_url: str = "https://www.runninghub.cn"
    runninghub_workflow_id: str = ""
    runninghub_video_node_id: str = "1"
    runninghub_video_field: str = "file"
    runninghub_audio_node_id: str = "2"
    runninghub_audio_field: str = "audio"
    runninghub_output_node_id: str = "4"
    runninghub_output_field: str = "format"
    runninghub_output_format: str = "mp4"
    runninghub_poll_seconds: float = Field(default=5.0, ge=1, le=60)
    runninghub_task_timeout_seconds: int = Field(default=900, ge=60, le=3600)
    tts_provider: str = "mock"
    tts_api_key: SecretStr = SecretStr("")

    payment_provider: str = "mock"
    storage_provider: str = "local"
    local_storage_path: str = "./storage"

    captcha_enabled: bool = True
    captcha_ttl_seconds: int = Field(default=300, ge=30, le=3600)

    admin_invite_code: SecretStr = SecretStr("tuyu-admin-2026")
    admin_port: int = 3001


settings = Settings()
