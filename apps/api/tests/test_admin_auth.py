from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.base import Base
from app.models import User, UserSession  # noqa: F401

INVITE = settings.admin_invite_code.get_secret_value()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_admin_register_rejects_wrong_invite_code(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/admin-register",
        json={
            "email": "boss@example.com",
            "password": "correct-horse-battery",
            "invite_code": "not-the-code",
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "invalid_admin_invite"
    assert settings.session_cookie_name not in response.cookies


def test_admin_register_creates_admin_and_unlocks_console(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/admin-register",
        json={
            "email": "boss@example.com",
            "password": "correct-horse-battery",
            "invite_code": INVITE,
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["role"] == "admin"
    assert settings.session_cookie_name in response.cookies

    console = client.get("/api/v1/admin/users")
    assert console.status_code == 200
    assert console.json()["items"][0]["email"] == "boss@example.com"


def test_admin_login_rejects_regular_account(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "person@example.com", "password": "correct-horse-battery"},
    )
    client.post("/api/v1/auth/logout")

    response = client.post(
        "/api/v1/auth/admin-login",
        json={"email": "person@example.com", "password": "correct-horse-battery"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "admin_required"
    assert settings.session_cookie_name not in response.cookies


def test_admin_login_accepts_admin_account(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/admin-register",
        json={
            "email": "boss@example.com",
            "password": "correct-horse-battery",
            "invite_code": INVITE,
        },
    )
    client.post("/api/v1/auth/logout")

    response = client.post(
        "/api/v1/auth/admin-login",
        json={"email": "boss@example.com", "password": "correct-horse-battery"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_admin_register_rejects_duplicate_account(client: TestClient) -> None:
    body = {
        "email": "boss@example.com",
        "password": "correct-horse-battery",
        "invite_code": INVITE,
    }
    assert client.post("/api/v1/auth/admin-register", json=body).status_code == 201

    duplicate = client.post("/api/v1/auth/admin-register", json=body)

    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_already_registered"
