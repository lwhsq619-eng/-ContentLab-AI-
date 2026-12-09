import time

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import captcha as captcha_module
from app.services.captcha import create_captcha, verify_captcha


def test_captcha_round_trip() -> None:
    captcha_id, image, code = create_captcha()
    assert image.startswith("data:image/png;base64,")
    assert len(code) == 4
    assert verify_captcha(captcha_id, code)
    # 一次性
    assert not verify_captcha(captcha_id, code)


def test_captcha_rejects_wrong_and_unknown() -> None:
    captcha_id, _, code = create_captcha()
    assert not verify_captcha(captcha_id, "ZZZZ")
    assert not verify_captcha("does-not-exist", code)
    assert not verify_captcha(None, code)
    assert not verify_captcha(captcha_id, "")


def test_captcha_rejects_expired() -> None:
    captcha_id, _, code = create_captcha()
    stored_code, _ = captcha_module._STORE[captcha_id]
    captcha_module._STORE[captcha_id] = (stored_code, time.time() - 1)
    assert not verify_captcha(captcha_id, code)


def test_captcha_case_insensitive() -> None:
    captcha_id, _, code = create_captcha()
    assert verify_captcha(captcha_id, f"  {code.lower()} ")


def test_captcha_endpoint_returns_image() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/auth/captcha")
    assert response.status_code == 200
    payload = response.json()
    assert payload["id"]
    assert payload["image"].startswith("data:image/png;base64,")
    assert response.headers["cache-control"] == "no-store"


def test_login_requires_captcha_when_enabled() -> None:
    settings.captcha_enabled = True
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "Password123"},
            )
    finally:
        settings.captcha_enabled = False
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "captcha_invalid"
