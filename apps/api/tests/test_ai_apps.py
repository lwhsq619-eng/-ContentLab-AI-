"""覆盖三个 RunningHub AI App 的目录与入参校验（不触发真实任务）。"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.models.base import Base
from app.services.ai_app_catalog import catalog

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, tmp_path) -> Generator[TestClient, None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_db() -> Generator[Session, None, None]:
        db = testing_factory()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr("app.api.routes.business.UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr("app.api.routes.business.SOURCE_STORAGE.root", tmp_path / "uploads")
    monkeypatch.setattr("app.api.routes.business.dispatch_ai_app_job", lambda job_id: None)
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register(client: TestClient) -> None:
    assert client.post(
        "/api/v1/auth/register", json={"email": "apps@example.com", "password": "correct-horse-battery"}
    ).status_code == 201


def test_catalog_lists_three_apps_without_node_details(client: TestClient) -> None:
    items = catalog()
    assert [item["id"] for item in items] == ["detail-sheet", "infinite-talk", "ltx-talk"]
    for item in items:
        assert item["cost"] > 0
        assert item["fields"]
        for field in item["fields"]:
            assert "node" not in field
    assert next(item for item in items if item["id"] == "ltx-talk")["output_kind"] == "video"


def test_run_requires_required_fields(client: TestClient) -> None:
    register(client)
    response = client.post("/api/v1/ai-apps/detail-sheet/run", json={"values": {}, "consent": True})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "field_required"


def test_video_app_requires_consent(client: TestClient) -> None:
    register(client)
    image = client.post("/api/v1/uploads/images", files={"file": ("a.png", PNG, "image/png")}).json()["path"]
    audio = client.post("/api/v1/uploads/sources", files={"file": ("a.wav", b"RIFF\x00\x00\x00\x00WAVE", "audio/wav")}).json()["path"]
    response = client.post(
        "/api/v1/ai-apps/ltx-talk/run",
        json={"values": {"portrait": image, "audio": audio}, "consent": False},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "consent_required"


def test_unknown_app_returns_404(client: TestClient) -> None:
    register(client)
    assert client.post("/api/v1/ai-apps/nope/run", json={"values": {}}).status_code == 404
