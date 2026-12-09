"""覆盖模板库、商品库、素材库、总览看板四个新功能。"""

from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.models.base import Base
from app.models.ai_job import AIJob
from app.services.product_page_renderer import ProductPageRenderer
from app.services.product_page_templates import catalog, resolve
from app.schemas.business import ProductPageOutput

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
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        test_client.db_factory = testing_factory  # type: ignore[attr-defined]
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register(client: TestClient, email: str = "buyer@example.com") -> None:
    assert client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-battery"}).status_code == 201


def upload(client: TestClient, name: str = "one.png") -> str:
    return client.post("/api/v1/uploads/images", files={"file": (name, PNG, "image/png")}).json()["path"]

def test_template_catalog_exposes_six_layouts() -> None:
    items = catalog()
    assert len(items) == 6
    assert {item["layout"] for item in items} == {"classic", "editorial", "aplus"}
    for item in items:
        assert item["colors"]["bg"].startswith("#")
    assert resolve("linen")["layout"] == "editorial"
    assert resolve("aplus")["palette"] == "midnight"
    assert resolve("unknown-theme")["id"] == "sage"


def test_new_layouts_render_their_own_markup() -> None:
    page = ProductPageOutput.model_validate(
        {
            "mode": "mock",
            "provider": "mock",
            "title": "Aurora Desk Lamp",
            "subtitle": "Warm light, quiet lines.",
            "badge": "New",
            "description": "A brushed brass desk lamp.",
            "price": "199.00",
            "product_facts": {"material": "brass"},
            "positioning": "Quiet desk light for reading.",
            "target_audience": "Home office",
            "selling_points": ["Dimmable", "Solid oak"],
            "highlights": [{"title": "Dimmable", "body": "Three levels."}],
            "sections": [{"type": "detail", "title": "Material", "body": "Brushed brass and oak."}],
            "specs": [{"label": "Power", "value": "12W"}],
            "faq": [{"question": "Warranty?", "answer": "Two years."}],
            "inferences": [],
            "source_notes": [],
            "notice": "示例页面",
        }
    )
    renderer = ProductPageRenderer()
    aplus = renderer.render_html(page, "aplus", images=[], embed_images=False)
    assert "ap-hero" in aplus and "ap-buybar" in aplus and "ap-mosaic" in aplus
    editorial = renderer.render_html(page, "linen", images=[], embed_images=False)
    assert "ed-hero" in editorial and "ed-services" in editorial
    assert "Songti SC" in editorial
    classic = renderer.render_html(page, "sage", images=[], embed_images=False)
    assert "ap-hero" not in classic and "ed-hero" not in classic


def test_page_templates_endpoint_requires_login(client: TestClient) -> None:
    assert client.get("/api/v1/page-templates").status_code == 401
    register(client)
    response = client.get("/api/v1/page-templates")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 6


def test_product_library_crud_is_user_scoped(client: TestClient) -> None:
    register(client)
    image = upload(client)
    created = client.post(
        "/api/v1/products",
        json={
            "name": "Aurora Desk Lamp",
            "price": "199.00",
            "brand": "Tuyu",
            "category": "灯具",
            "selling_points": ["三档调光", " "],
            "specifications": "12W / 3000K",
            "theme": "linen",
            "image_paths": [image],
        },
    )
    assert created.status_code == 201
    product = created.json()
    assert product["selling_points"] == ["三档调光"]
    assert product["status"] == "ready"

    assert client.post("/api/v1/products", json={"name": ""}).status_code == 422
    assert client.post("/api/v1/products", json={"name": "Bad", "theme": "nope"}).status_code == 422

    updated = client.post(
        f"/api/v1/products/{product['id']}",
        json={"name": "Aurora 2", "price": "189.00", "theme": "aplus", "status": "draft"},
    )
    assert updated.status_code == 200
    assert updated.json()["theme"] == "aplus" and updated.json()["status"] == "draft"

    assert len(client.get("/api/v1/products?status=draft").json()["items"]) == 1
    assert [item["name"] for item in client.get("/api/v1/products").json()["items"]] == ["Aurora 2"]

    other = TestClient(app)
    other.post("/api/v1/auth/register", json={"email": "other@example.com", "password": "correct-horse-battery"})
    assert other.get("/api/v1/products").json()["items"] == []
    assert other.post(f"/api/v1/products/{product['id']}/archive").status_code == 404

    archived = client.post(f"/api/v1/products/{product['id']}/archive")
    assert archived.status_code == 200
    assert client.get("/api/v1/products").json()["items"] == []


def test_product_rejects_foreign_image(client: TestClient) -> None:
    register(client)
    assert client.post(
        "/api/v1/products", json={"name": "Ghost", "image_paths": ["/uploads/9999/not-mine.png"]}
    ).status_code == 422


def test_assets_list_and_delete_are_scoped(client: TestClient) -> None:
    register(client)
    url = upload(client, "a.png")
    name = url.rsplit("/", 1)[-1]
    items = client.get("/api/v1/assets").json()["items"]
    assert [item["name"] for item in items] == [name]
    assert items[0]["kind"] == "image"
    assert items[0]["url"].startswith("/api/v1/uploads/images/")
    assert client.get(items[0]["url"]).status_code == 200

    assert client.post("/api/v1/assets/delete", json={"name": "../secret"}).status_code == 422
    assert client.post("/api/v1/assets/delete", json={"name": "missing.png"}).status_code == 404
    assert client.post("/api/v1/assets/delete", json={"name": name}).status_code == 200
    assert client.get("/api/v1/assets").json()["items"] == []


def test_stats_overview_counts_jobs_and_balance(client: TestClient) -> None:
    register(client)
    stats = client.get("/api/v1/stats/overview").json()
    assert stats["balance"] == 0
    assert stats["jobs_total"] == 0 and stats["success_rate"] == 0
    assert stats["recent_jobs"] == []
    order = client.post("/api/v1/orders", json={"package_id": "starter"}).json()
    client.post(f"/api/v1/orders/{order['id']}/mock-payment", json={"outcome": "success"})
    assert client.get("/api/v1/stats/overview").json()["balance"] > 0


def test_stats_overview_tolerates_naive_job_timestamps(client: TestClient) -> None:
    """sqlite 落库的是 naive 时间，看板聚合不能因此 500。"""
    register(client)
    user = client.get("/api/v1/auth/me").json()
    stamp = datetime.now(timezone.utc).replace(tzinfo=None)
    with client.db_factory() as db:  # type: ignore[attr-defined]
        db.add(
            AIJob(
                user_id=user["id"],
                request_key="naive-1",
                kind="product_page",
                status="succeeded",
                prompt="",
                input_data={},
                credits_charged=10,
                created_at=stamp,
                updated_at=stamp,
            )
        )
        db.commit()
    stats = client.get("/api/v1/stats/overview")
    assert stats.status_code == 200
    body = stats.json()
    assert body["jobs_total"] == 1 and body["jobs_week"] == 1 and body["success_rate"] == 100
    assert body["recent_jobs"][0]["created_at"].endswith("+00:00")
