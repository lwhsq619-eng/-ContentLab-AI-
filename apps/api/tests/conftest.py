import os

# Tests must never call paid external providers. Force the deterministic mocks
# before the application settings module is imported.
os.environ["LLM_PROVIDER"] = "mock"
os.environ["MULTIMODAL_PROVIDER"] = "mock"
os.environ["DIGITAL_HUMAN_PROVIDER"] = "mock"
os.environ["CAPTCHA_ENABLED"] = "false"
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
