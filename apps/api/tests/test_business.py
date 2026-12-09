from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.errors import AppError
from app.main import app
from app.models import AIJob, User
from app.models.base import Base
from app.services.job_service import run_avatar_job
from app.workflows.product_page.workflow import ProductPageWorkflow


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

    def run_product_job(job_id: int) -> None:
        db = testing_factory()
        try:
            job = db.get(AIJob, job_id)
            if job is not None:
                try:
                    ProductPageWorkflow().run_queued_job(db, job)
                except AppError:
                    pass
        finally:
            db.close()

    monkeypatch.setattr(
        "app.api.routes.business.dispatch_avatar_job",
        lambda job_id: run_avatar_job(job_id, testing_factory),
    )
    monkeypatch.setattr(
        "app.api.routes.business.dispatch_product_page_job",
        run_product_job,
    )
    monkeypatch.setattr("app.api.routes.business.UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr("app.api.routes.business.SOURCE_STORAGE.root", tmp_path / "uploads")
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register(client: TestClient, email: str = "buyer@example.com") -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct-horse-battery"},
    )
    assert response.status_code == 201


def buy_credits(client: TestClient, package_id: str = "starter") -> int:
    order = client.post("/api/v1/orders", json={"package_id": package_id})
    assert order.status_code == 201
    paid = client.post(f"/api/v1/orders/{order.json()['id']}/mock-payment", json={"outcome": "success"})
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    return order.json()["id"]


# 最小 MP4 头（4 字节长度 + ftyp box），后端只校验容器签名与大小
SAMPLE_VIDEO = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41" + b"\x00" * 128


def upload_video(client: TestClient) -> str:
    response = client.post(
        "/api/v1/uploads/videos", files={"file": ("presenter.mp4", SAMPLE_VIDEO, "video/mp4")}
    )
    assert response.status_code == 201, response.text
    return response.json()["path"]


def avatar_payload(client: TestClient, **overrides) -> dict:
    payload = {
        "video_path": upload_video(client),
        "mode": "script",
        "script": "A complete script for a product video.",
        "aspect_ratio": "9:16",
        "consent": True,
        "video_duration_ms": 12_000,
    }
    payload.update(overrides)
    return payload


def test_mock_payment_is_confirmed_by_api_and_credits_are_idempotent(client: TestClient) -> None:
    register(client)
    order_id = buy_credits(client)

    balance = client.get("/api/v1/credits").json()["balance"]
    duplicate = client.post(f"/api/v1/orders/{order_id}/mock-payment", json={"outcome": "success"})

    assert balance == 100
    assert duplicate.status_code == 409
    assert client.get("/api/v1/credits").json()["balance"] == 100
    orders = client.get("/api/v1/orders").json()["items"]
    assert len(orders) == 1
    assert orders[0]["status"] == "paid"


def test_payment_failure_does_not_add_credits(client: TestClient) -> None:
    register(client)
    order = client.post("/api/v1/orders", json={"package_id": "starter"}).json()

    failed = client.post(
        f"/api/v1/orders/{order['id']}/mock-payment", json={"outcome": "failure"}
    )

    assert failed.json()["status"] == "failed"
    assert client.get("/api/v1/credits").json()["balance"] == 0


def test_avatar_job_completes_in_demo_mode_without_charging(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    response = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(client, aspect_ratio="9:16"),
    )

    assert response.status_code == 202
    job = client.get(f"/api/v1/avatar-jobs/{response.json()['id']}").json()
    assert job["status"] == "succeeded"
    assert job["result"]["mode"] == "demo"
    assert job["result"]["preview_url"] is None
    assert job["result"]["demo_refunded"] is True
    # 演示供应商出不了片，点数原额退回
    assert client.get("/api/v1/credits").json()["balance"] == 100
    reasons = [entry["reason"] for entry in client.get("/api/v1/credits").json()["ledger"]]
    assert "avatar_demo_refund" in reasons


def test_insufficient_credits_cannot_create_paid_generation(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(client, aspect_ratio="16:9"),
    )

    assert response.status_code == 402
    assert response.json()["error"]["code"] == "insufficient_credits"
    assert client.get("/api/v1/avatar-jobs").json()["items"] == []


def test_queue_dispatch_failure_records_failure_and_refunds(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    register(client)
    buy_credits(client)

    def fail_dispatch(_job_id: int) -> None:
        raise RuntimeError("Redis unavailable")

    monkeypatch.setattr("app.api.routes.business.dispatch_avatar_job", fail_dispatch)
    response = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(client, aspect_ratio="16:9"),
    )

    assert response.status_code == 503
    job = client.get("/api/v1/tasks/1").json()
    assert job["status"] == "failed"
    assert job["current_step"] == "queue_dispatch"
    assert client.get("/api/v1/credits").json()["balance"] == 100


def test_failed_avatar_provider_refunds_credits(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.providers.registry import digital_human_provider

    def fail_generation(*_args, **_kwargs):
        raise RuntimeError("provider unavailable")

    register(client)
    buy_credits(client)
    monkeypatch.setattr(digital_human_provider, "generate_video", fail_generation)

    response = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(client, aspect_ratio="1:1"),
    )

    assert response.status_code == 202
    job = client.get(f"/api/v1/avatar-jobs/{response.json()['id']}").json()
    assert job["status"] == "failed"
    assert "退回" in job["error"]
    assert job["attempt_count"] == 3
    assert job["completed_at"]
    assert client.get("/api/v1/credits").json()["balance"] == 100
    reasons = [entry["reason"] for entry in client.get("/api/v1/credits").json()["ledger"]]
    assert "avatar_failure_refund" in reasons


def test_completed_tasks_expose_steps_progress_and_provider(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    response = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(client, aspect_ratio="16:9"),
    )
    task = client.get(f"/api/v1/tasks/{response.json()['id']}").json()

    assert task["status"] == "succeeded"
    assert task["progress"] == 100
    assert task["started_at"] and task["completed_at"]
    assert task["provider"] == "mock-digital-human-demo"
    names = [step["name"] for step in task["steps"]]
    assert "completed" in names and names[-1] == "demo_refund"
    assert task["result_url"] is None


def test_product_page_workflow_can_be_submitted_as_idempotent_async_job(client: TestClient) -> None:
    register(client)
    buy_credits(client, "creator")
    payload = {
        "name": "Queued Product",
        "price": "22.00",
        "selling_points": ["Merchant supplied benefit"],
        "theme": "sage",
    }

    submitted = client.post(
        "/api/v1/product-page-jobs",
        json=payload,
        headers={"Idempotency-Key": "queued-product-1"},
    )
    task_id = submitted.json()["id"]
    task = client.get(f"/api/v1/tasks/{task_id}").json()
    retry = client.post(
        "/api/v1/product-page-jobs",
        json=payload,
        headers={"Idempotency-Key": "queued-product-1"},
    )

    assert submitted.status_code == 202
    assert task["kind"] == "product_page"
    assert task["status"] == "succeeded"
    assert task["progress"] == 100
    assert retry.json()["id"] == task_id
    assert client.get("/api/v1/credits").json()["balance"] == 490


def test_async_product_job_with_foreign_upload_path_fails_and_refunds(client: TestClient) -> None:
    register(client)
    buy_credits(client, "creator")
    response = client.post(
        "/api/v1/product-page-jobs",
        headers={"Idempotency-Key": "foreign-source-1"},
        json={
            "name": "Private Source",
            "price": "22.00",
            "selling_points": ["Supplied claim"],
            "source_paths": ["/uploads/999/secret.txt"],
        },
    )

    task = client.get(f"/api/v1/tasks/{response.json()['id']}").json()

    assert response.status_code == 202
    assert task["status"] == "failed"
    assert "退回" in task["error"]
    assert client.get("/api/v1/credits").json()["balance"] == 500


def test_retried_generation_requests_do_not_double_charge(client: TestClient) -> None:
    register(client)
    buy_credits(client, "creator")
    avatar_body = avatar_payload(client, aspect_ratio="16:9")
    first_job = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_body,
        headers={"Idempotency-Key": "avatar-request-1"},
    ).json()
    retry_job = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_body,
        headers={"Idempotency-Key": "avatar-request-1"},
    ).json()
    assert first_job["id"] == retry_job["id"]

    product_payload = {
        "name": "Everyday Bottle",
        "price": "29.90",
        "selling_points": ["Reusable"],
        "theme": "sage",
    }
    first_page = client.post(
        "/api/v1/product-pages",
        json=product_payload,
        headers={"Idempotency-Key": "product-request-1"},
    ).json()
    retry_page = client.post(
        "/api/v1/product-pages",
        json=product_payload,
        headers={"Idempotency-Key": "product-request-1"},
    ).json()
    assert first_page["id"] == retry_page["id"]
    assert client.get("/api/v1/credits").json()["balance"] == 490


def test_image_upload_checks_format_size_and_owner(client: TestClient) -> None:
    register(client)
    valid_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
    upload = client.post(
        "/api/v1/uploads/images",
        files={"file": ("sample.png", valid_png, "image/png")},
    )
    assert upload.status_code == 201
    filename = upload.json()["filename"]
    assert client.get(f"/api/v1/uploads/images/{filename}").status_code == 200
    assert client.post(
        "/api/v1/uploads/images",
        files={"file": ("script.svg", b"<svg/>", "image/svg+xml")},
    ).status_code == 415
    assert client.post(
        "/api/v1/uploads/images",
        files={"file": ("fake.png", b"not png", "image/png")},
    ).status_code == 415

    other_user = TestClient(app)
    register(other_user, "image-owner@example.com")
    assert other_user.get(f"/api/v1/uploads/images/{filename}").status_code == 404


def test_product_page_supports_image_gallery_and_embeds_images_in_export(client: TestClient) -> None:
    register(client)
    buy_credits(client, "creator")
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
    first = client.post(
        "/api/v1/uploads/images", files={"file": ("one.png", png, "image/png")}
    ).json()["path"]
    second = client.post(
        "/api/v1/uploads/images", files={"file": ("two.png", png, "image/png")}
    ).json()["path"]

    generated = client.post(
        "/api/v1/product-pages",
        json={
            "name": "Gallery Bottle",
            "price": "39.00",
            "selling_points": ["Leak resistant"],
            "theme": "sage",
            "image_paths": [first, second],
        },
    )
    assert generated.status_code == 201
    page = generated.json()
    assert page["image_paths"] == [first, second]
    assert page["image_path"] == first

    export = client.get(f"/api/v1/product-pages/{page['id']}/export.html")
    assert export.status_code == 200
    assert "data:image/png;base64," in export.text
    assert export.text.count("<img") >= 2
    inline = client.get(f"/api/v1/product-pages/{page['id']}/export.html?inline=1")
    assert inline.headers["content-disposition"].startswith("inline")


def test_image_analysis_returns_visible_facts(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    register(client)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
    upload = client.post(
        "/api/v1/uploads/images", files={"file": ("one.png", png, "image/png")}
    ).json()

    class FakeVision:
        name = "fake-vision"
        timeout_seconds = 5

        def understand_image(self, _path: str) -> dict:
            return {
                "facts": {"product_name": "电动剃须刀", "brand": "KONKA"},
                "source_notes": ["图片中可见 KONKA 标识。"],
                "mode": "live",
            }

    monkeypatch.setattr("app.api.routes.business.multimodal_provider", FakeVision())
    response = client.post(
        "/api/v1/product-images/analyze", json={"image_paths": [upload["path"]]}
    )
    assert response.status_code == 200
    assert response.json()["facts"]["brand"] == "KONKA"
    assert response.json()["provider"] == "fake-vision"


def test_unsupported_audio_analysis_fails_task_and_refunds_credits(client: TestClient) -> None:
    register(client)
    buy_credits(client)
    audio = b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 12
    upload = client.post(
        "/api/v1/uploads/sources",
        files={"file": ("voice.wav", audio, "audio/wav")},
    )
    assert upload.status_code == 201

    failed = client.post(
        "/api/v1/product-pages",
        headers={"Idempotency-Key": "audio-product-1"},
        json={
            "name": "Voice Brief Product",
            "price": "12.00",
            "selling_points": ["Lightweight"],
            "source_paths": [upload.json()["path"]],
        },
    )

    assert failed.status_code == 502
    task = client.get("/api/v1/tasks/1").json()
    assert task["kind"] == "product_page"
    assert task["status"] == "failed"
    assert "退回" in task["error"]
    assert client.get("/api/v1/credits").json()["balance"] == 100


def test_product_page_generates_edits_versions_exports_and_is_user_scoped(client: TestClient) -> None:
    register(client)
    buy_credits(client, "creator")
    generated = client.post(
        "/api/v1/product-pages",
        json={
            "name": "Everyday Bottle",
            "price": "29.90",
            "selling_points": ["Leak resistant", "Reusable"],
            "specifications": "500 ml",
            "theme": "sage",
        },
    )
    assert generated.status_code == 201
    page_id = generated.json()["id"]
    assert generated.json()["data"]["mode"] == "demo"
    assert generated.json()["data"]["sections"]
    assert generated.json()["data"]["product_facts"]["price"] == "29.90"
    assert generated.json()["data"]["inferences"]
    assert generated.json()["job_id"] is not None
    task = client.get(f"/api/v1/tasks/{generated.json()['job_id']}").json()
    assert task["status"] == "succeeded" and task["progress"] == 100
    edited_data = generated.json()["data"]
    edited_data["title"] = "Updated headline"
    edited_data["sections"].append({"type": "faq", "title": "FAQ", "body": "Easy to clean."})

    edited = client.put(
        f"/api/v1/product-pages/{page_id}",
        json={"title": "Updated headline", "theme": "amber", "data": edited_data},
    )
    assert edited.status_code == 200
    assert len(client.get(f"/api/v1/product-pages/{page_id}/versions").json()["items"]) == 1
    export = client.get(f"/api/v1/product-pages/{page_id}/export.html")
    assert export.status_code == 200
    assert "Updated headline" in export.text
    assert "FAQ" in export.text

    other_user = TestClient(app)
    register(other_user, "another@example.com")
    assert other_user.get(f"/api/v1/product-pages/{page_id}").status_code == 404
    assert other_user.get(f"/api/v1/product-pages/{page_id}/export.html").status_code == 404


def test_admin_routes_are_forbidden_for_regular_users(client: TestClient) -> None:
    register(client)
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/jobs").status_code == 403


def test_admin_routes_require_admin_role(client: TestClient) -> None:
    register(client)
    db = next(app.dependency_overrides[get_db]())
    try:
        user = db.query(User).filter_by(email="buyer@example.com").one()
        user.role = "admin"
        db.commit()
    finally:
        db.close()
    assert client.get("/api/v1/admin/users").status_code == 200


def test_avatar_job_requires_consent_before_charging(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    response = client.post("/api/v1/avatar-jobs", json=avatar_payload(client, consent=False))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "consent_required"
    assert client.get("/api/v1/credits").json()["balance"] == 100
    assert client.get("/api/v1/avatar-jobs").json()["items"] == []


def test_avatar_audio_mode_requires_audio_track(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    missing = client.post("/api/v1/avatar-jobs", json=avatar_payload(client, mode="audio", script=None))
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "audio_required"

    audio = client.post(
        "/api/v1/uploads/sources",
        files={"file": ("voice.wav", b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE" + b"\x00" * 56, "audio/wav")},
    )
    assert audio.status_code == 201
    created = client.post(
        "/api/v1/avatar-jobs",
        json=avatar_payload(
            client,
            mode="audio",
            script=None,
            audio_path=audio.json()["path"],
            audio_name="我的口播.wav",
        ),
    )
    assert created.status_code == 202
    job = client.get(f"/api/v1/avatar-jobs/{created.json()['id']}").json()
    assert job["input_data"]["mode"] == "audio"
    assert job["input_data"]["audio_path"] == audio.json()["path"]
    # 任务标题用用户原始文件名，不暴露服务器上的随机文件名
    assert job["prompt"] == "音频驱动口播 · 我的口播.wav"


def test_avatar_script_mode_rejects_short_script(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    response = client.post("/api/v1/avatar-jobs", json=avatar_payload(client, script="太短"))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "script_required"


def test_avatar_video_upload_checks_type_signature_and_owner(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    wrong_type = client.post(
        "/api/v1/uploads/videos", files={"file": ("clip.avi", b"RIFF", "video/x-msvideo")}
    )
    assert wrong_type.status_code == 415
    assert wrong_type.json()["error"]["code"] == "unsupported_video_type"

    fake_mp4 = client.post(
        "/api/v1/uploads/videos", files={"file": ("fake.mp4", b"not-a-video", "video/mp4")}
    )
    assert fake_mp4.status_code == 415
    assert fake_mp4.json()["error"]["code"] == "invalid_video_content"

    owner_path = upload_video(client)
    register(client, email="other@example.com")
    buy_credits(client)
    stolen = client.post("/api/v1/avatar-jobs", json=avatar_payload(client, video_path=owner_path))
    assert stolen.status_code == 422
    assert stolen.json()["error"]["code"] == "video_asset_not_found"


def test_avatar_video_duration_out_of_range_is_rejected(client: TestClient) -> None:
    register(client)
    buy_credits(client)

    response = client.post("/api/v1/avatar-jobs", json=avatar_payload(client, video_duration_ms=1_000))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_video_duration"


def test_script_mode_is_rejected_when_workflow_only_accepts_audio(
    client: TestClient, monkeypatch
) -> None:
    from app.api.routes import business as business_routes

    class AudioOnlyProvider:
        name = "runninghub-heygem"
        mode = "integrated"
        timeout_seconds = 900
        supports_script = False
        supports_audio = True

    monkeypatch.setattr(business_routes, "digital_human_provider", AudioOnlyProvider())
    register(client)
    buy_credits(client)

    response = client.post("/api/v1/avatar-jobs", json=avatar_payload(client))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "script_mode_unavailable"
    # 拦在计费之前：点数不动，任务也不进队列
    assert client.get("/api/v1/credits").json()["balance"] == 100
    assert client.get("/api/v1/avatar-jobs").json()["items"] == []
