from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.models.base import Base
from app.models import User, UserSession  # noqa: F401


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


def register(client: TestClient, email: str = "person@example.com") -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct-horse-battery"},
    )
    assert response.status_code == 201
    return response.json()


def test_register_creates_real_user_and_authenticated_session(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "person@example.com", "password": "correct-horse-battery"},
    )
    user = response.json()

    assert response.status_code == 201
    assert user["email"] == "person@example.com"
    assert "password_hash" not in user
    assert client.cookies.get("ai_studio_session")
    assert client.cookies.get("ai_studio_session") not in {"", None}
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json() == user


def test_login_rejects_wrong_password_and_accepts_correct_password(client: TestClient) -> None:
    register(client)
    client.post("/api/v1/auth/logout")

    rejected = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.com", "password": "incorrect-password"},
    )
    assert rejected.status_code == 401
    assert rejected.json()["error"]["code"] == "invalid_credentials"

    accepted = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.com", "password": "correct-horse-battery"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["email"] == "person@example.com"
    assert client.get("/api/v1/auth/me").status_code == 200


def test_logout_revokes_session_and_protected_endpoint_requires_auth(client: TestClient) -> None:
    register(client)
    assert client.get("/api/v1/auth/me").status_code == 200

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_users_receive_isolated_sessions_and_current_user_data(client: TestClient) -> None:
    first_user = register(client, "first@example.com")
    first_cookie = client.cookies.get("ai_studio_session")
    second_client = TestClient(app)
    second_user = register(second_client, "second@example.com")

    assert first_user["id"] != second_user["id"]
    assert second_client.get("/api/v1/auth/me").json()["email"] == "second@example.com"

    client.cookies.set("ai_studio_session", first_cookie)
    assert client.get("/api/v1/auth/me").json()["email"] == "first@example.com"


def test_invalid_registration_is_rejected_with_schema_error(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "a", "password": "short"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert len(response.json()["error"]["details"]) == 2


def test_duplicate_registration_does_not_create_another_account(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/api/v1/auth/register",
        json={"email": "PERSON@example.com", "password": "another-correct-password"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"

