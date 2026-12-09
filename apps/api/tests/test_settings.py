from pathlib import Path

from pydantic import SecretStr

from app.core.config import Settings, settings
from app.providers.llm.mock import MockLLMProvider
from app.providers.registry import build_llm_provider, build_multimodal_provider


ROOT = Path(__file__).resolve().parents[3]


def test_settings_load_every_environment_variable_from_example(monkeypatch) -> None:
    example_keys = {
        line.partition("=")[0]
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }

    values = {
        key: f"test-{key.lower()}"
        for key in example_keys
    }
    values.update(
        {
            "APP_ENV": "test",
            "DEBUG": "false",
            "POSTGRES_DB": "ai_studio_test",
            "POSTGRES_USER": "test_user",
            "POSTGRES_PASSWORD": "test-db-password",
            "DATABASE_URL": "sqlite:///./test.db",
            "REDIS_URL": "redis://localhost:6380/2",
            "TASK_RUN_INLINE": "true",
            "SESSION_TTL_HOURS": "24",
            "SESSION_COOKIE_SECURE": "true",
            "SECRET_KEY": "test-secret",
            "FRONTEND_ORIGIN": "https://frontend.example.test",
            "API_INTERNAL_URL": "http://api.example.test:8000",
            "LLM_PROVIDER": "deepseek",
            "DEEPSEEK_API_KEY": "test-deepseek-key",
            "DEEPSEEK_BASE_URL": "https://deepseek.example.test/v1",
            "DEEPSEEK_MODEL": "test-model",
            "MULTIMODAL_PROVIDER": "dashscope",
            "DASHSCOPE_API_KEY": "test-dashscope-key",
            "DASHSCOPE_BASE_URL": "https://bailian.example.test/v1",
            "DASHSCOPE_REGION": "cn-hangzhou",
            "DASHSCOPE_VL_MODEL": "test-vl-model",
            "DASHSCOPE_LLM_MODEL": "test-llm-model",
            "PROVIDER_TIMEOUT_SECONDS": "90",
            "DIGITAL_HUMAN_PROVIDER": "bailian",
            "TTS_PROVIDER": "mock",
            "TTS_API_KEY": "",
            "PAYMENT_PROVIDER": "mock",
            "STORAGE_PROVIDER": "local",
            "LOCAL_STORAGE_PATH": "./test-storage",
            "CAPTCHA_ENABLED": "true",
            "CAPTCHA_TTL_SECONDS": "120",
            "ADMIN_PORT": "3001",
            "ADMIN_INVITE_CODE": "test-admin-invite",
        }
    )
    for key, value in values.items():
        monkeypatch.setenv(key, value)

    settings = Settings(_env_file=None)

    assert {key.lower() for key in example_keys} <= set(Settings.model_fields)
    assert settings.app_env == "test"
    assert settings.debug is False
    assert settings.postgres_db == "ai_studio_test"
    assert settings.postgres_user == "test_user"
    assert settings.postgres_password.get_secret_value() == "test-db-password"
    assert settings.database_url == "sqlite:///./test.db"
    assert settings.redis_url == "redis://localhost:6380/2"
    assert settings.task_run_inline is True
    assert settings.session_ttl_hours == 24
    assert settings.session_cookie_secure is True
    assert settings.secret_key.get_secret_value() == "test-secret"
    assert settings.frontend_origin == "https://frontend.example.test"
    assert settings.api_internal_url == "http://api.example.test:8000"
    assert settings.llm_provider == "deepseek"
    assert settings.deepseek_api_key.get_secret_value() == "test-deepseek-key"
    assert settings.deepseek_base_url == "https://deepseek.example.test/v1"
    assert settings.deepseek_model == "test-model"
    assert settings.multimodal_provider == "dashscope"
    assert settings.dashscope_api_key.get_secret_value() == "test-dashscope-key"
    assert settings.dashscope_base_url == "https://bailian.example.test/v1"
    assert settings.dashscope_region == "cn-hangzhou"
    assert settings.dashscope_vl_model == "test-vl-model"
    assert settings.dashscope_llm_model == "test-llm-model"
    assert settings.provider_timeout_seconds == 90
    assert settings.digital_human_provider == "bailian"
    assert settings.tts_provider == "mock"
    assert settings.tts_api_key.get_secret_value() == ""
    assert settings.payment_provider == "mock"
    assert settings.storage_provider == "local"
    assert settings.local_storage_path == "./test-storage"


def test_llm_builder_falls_back_to_mock_without_api_key(monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "deepseek")
    monkeypatch.setattr(settings, "deepseek_api_key", SecretStr(""))

    provider = build_llm_provider()

    assert isinstance(provider, MockLLMProvider)


def test_llm_builder_uses_dashscope_adapter_when_key_is_present(monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "dashscope")
    monkeypatch.setattr(settings, "dashscope_api_key", SecretStr("test-key"))

    provider = build_llm_provider()

    assert provider.name == f"dashscope:{settings.dashscope_llm_model}"
    assert "test-key" not in provider.name


def test_multimodal_builder_uses_vision_adapter_when_key_is_present(monkeypatch) -> None:
    monkeypatch.setattr(settings, "multimodal_provider", "dashscope")
    monkeypatch.setattr(settings, "dashscope_api_key", SecretStr("test-key"))

    provider = build_multimodal_provider()

    assert provider.name == f"dashscope:{settings.dashscope_vl_model}"
