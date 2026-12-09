import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.errors import AppError
from app.models.ai_job import AIJob, ProductPage, ProductPageVersion
from app.models.billing import CreditLedger, Order
from app.models.shop_order import ShopOrder
from app.models.user import User
from app.providers.registry import digital_human_provider, multimodal_provider, provider_status
from app.providers.timeout import call_provider
from app.schemas.business import (
    MAX_PRODUCT_IMAGES, AIAppRunInput, AvatarJobInput, DetailListingInput, MockPaymentInput, OrderCreate,
    ProductImageAnalyzeInput, ProductInput, ProductLibraryInput, ProductPageOutput, ProductPageUpdate,
    ShopOrderCreate,
)
from app.services.ai_app_catalog import catalog as ai_app_catalog
from app.services.ai_app_catalog import resolve as resolve_ai_app
from app.services.ai_app_runner import resolve_output
from app.services.billing_service import BillingService, PACKAGES
from app.services.job_service import (
    create_ai_app_job, create_avatar_job, generate_product_page, run_ai_app_job, run_avatar_job,
)
from app.services.product_page_renderer import ProductPageRenderer
from app.services.storage.source import LocalSourceStorageService
from app.services.storage.video import LocalVideoStorageService
from app.tasks import process_avatar_job, process_product_page_job
from app.workflows.product_page.workflow import ProductPageWorkflow
from app.workflows.task_state import record_step

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["business"])
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
SOURCE_STORAGE = LocalSourceStorageService(UPLOAD_DIR)
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_VIDEO_BYTES = 100 * 1024 * 1024
ALLOWED_VIDEO_TYPES = {"video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm"}
VIDEO_SUFFIXES = set(ALLOWED_VIDEO_TYPES.values())
AUDIO_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg"}
VIDEO_STORAGE = LocalVideoStorageService()


def dispatch_avatar_job(job_id: int) -> None:
    if settings.task_run_inline:
        if getattr(digital_human_provider, "background", False):
            # 真实供应商一次生成要几分钟：放后台线程，提交请求立刻返回 202
            threading.Thread(
                target=run_avatar_job,
                args=(job_id, SessionLocal),
                name=f"avatar-job-{job_id}",
                daemon=True,
            ).start()
            return
        run_avatar_job(job_id, SessionLocal)
        return
    process_avatar_job.delay(job_id)


def dispatch_ai_app_job(job_id: int) -> None:
    """AI App 一次几分钟，必须后台线程跑，提交接口立刻返回 202。"""
    if settings.task_run_inline:
        threading.Thread(
            target=_run_ai_app_and_chain,
            args=(job_id,),
            name=f"ai-app-job-{job_id}",
            daemon=True,
        ).start()
        return
    _run_ai_app_and_chain(job_id)


def _run_ai_app_and_chain(job_id: int) -> None:
    """跑完当前任务后，把本地排队里的下一条自动接着跑（RunningHub 单账号并发为 1）。"""
    run_ai_app_job(job_id, SessionLocal)
    db = SessionLocal()
    try:
        job = db.get(AIJob, job_id)
        if job is None:
            return
        nxt = db.scalar(
            select(AIJob)
            .where(
                AIJob.user_id == job.user_id,
                AIJob.kind == "ai_app",
                AIJob.status == "queued",
                AIJob.id != job_id,
            )
            .order_by(AIJob.id.asc())
        )
        if nxt is not None:
            nxt.current_step = "ai_app_queued"
            db.commit()
            dispatch_ai_app_job(nxt.id)
    finally:
        db.close()


def dispatch_product_page_job(job_id: int) -> None:
    if settings.task_run_inline:
        db = SessionLocal()
        try:
            job = db.get(AIJob, job_id)
            if job is not None:
                ProductPageWorkflow().run_queued_job(db, job)
        finally:
            db.close()
        return
    process_product_page_job.delay(job_id)


def row_dict(row) -> dict:
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def user_upload_path(user_id: int, uri: str, suffixes: set[str], code: str = "asset_not_found") -> Path:
    """把 /uploads/{user_id}/{name} 解析成本地文件，顺带校验归属与类型。"""
    prefix = f"/uploads/{user_id}/"
    if not uri.startswith(prefix):
        raise AppError(422, code, "The asset does not belong to the current account.")
    name = uri[len(prefix) :]
    if not name or Path(name).name != name:
        raise AppError(422, code, "The asset path is invalid.")
    path = UPLOAD_DIR / str(user_id) / name
    if not path.is_file() or path.suffix.lower() not in suffixes:
        raise AppError(422, code, "The asset was not found, please upload it again.")
    return path


def product_payload(payload: ProductInput) -> dict:
    data = payload.model_dump()
    image_uris = payload.all_image_paths()
    data["image_paths"] = image_uris
    data["image_path"] = image_uris[0] if image_uris else None
    return data


@router.get("/credits/packages")
def packages() -> dict:
    return {"items": [{"id": key, **value} for key, value in PACKAGES.items()]}


@router.get("/credits")
def credits(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    account = BillingService(db).account(user.id)
    db.commit()
    rows = db.scalars(
        select(CreditLedger).where(CreditLedger.user_id == user.id).order_by(CreditLedger.created_at.desc())
    ).all()
    return {"balance": account.balance, "ledger": [row_dict(row) for row in rows]}


@router.post("/orders", status_code=201)
def create_order(payload: OrderCreate, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    return row_dict(BillingService(db).create_order(user.id, payload.package_id))


@router.get("/orders")
def list_orders(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.post("/orders/{order_id}/mock-payment")
def mock_payment(order_id: int, payload: MockPaymentInput, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    order = BillingService(db).settle_mock_payment(user.id, order_id, payload.outcome)
    logger.info("Mock payment order_id=%s outcome=%s", order_id, order.status)
    return row_dict(order)


@router.post("/uploads/images", status_code=201)
async def upload_image(user: CurrentUser, file: UploadFile = File(...)) -> dict:
    extension = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if not extension:
        raise AppError(415, "unsupported_image_type", "Only JPEG, PNG, and WebP images are supported.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise AppError(413, "invalid_image_size", "Image must be between 1 byte and 5 MB.")
    signatures = {".jpg": content.startswith(b"\xff\xd8\xff"), ".png": content.startswith(b"\x89PNG\r\n\x1a\n"), ".webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP"}
    if not signatures[extension]:
        raise AppError(415, "invalid_image_content", "The uploaded file does not match its image type.")
    user_dir = UPLOAD_DIR / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}{extension}"
    (user_dir / name).write_bytes(content)
    return {"path": f"/uploads/{user.id}/{name}", "filename": name}


@router.post("/uploads/sources", status_code=201)
async def upload_product_source(user: CurrentUser, file: UploadFile = File(...)) -> dict:
    allowed = {
        "text/plain": ".txt",
        "application/pdf": ".pdf",
        "audio/mpeg": ".mp3",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/mp4": ".m4a",
        "audio/ogg": ".ogg",
    }
    extension = allowed.get(file.content_type or "")
    if not extension:
        raise AppError(415, "unsupported_source_type", "Supported sources: TXT, PDF, MP3, WAV, M4A, and OGG.")
    content = await file.read(10 * 1024 * 1024 + 1)
    if not content or len(content) > 10 * 1024 * 1024:
        raise AppError(413, "invalid_source_size", "Source files must be between 1 byte and 10 MB.")
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise AppError(415, "invalid_source_content", "The uploaded file is not a valid PDF.")
    if extension == ".txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AppError(415, "invalid_source_content", "Text documents must use UTF-8 encoding.") from exc
    if extension == ".wav" and not (content.startswith(b"RIFF") and content[8:12] == b"WAVE"):
        raise AppError(415, "invalid_source_content", "The uploaded file is not a valid WAV.")
    if extension == ".ogg" and not content.startswith(b"OggS"):
        raise AppError(415, "invalid_source_content", "The uploaded file is not a valid OGG audio file.")
    if extension == ".mp3" and not (content.startswith(b"ID3") or content[:1] == b"\xff"):
        raise AppError(415, "invalid_source_content", "The uploaded file is not a valid MP3.")
    if extension == ".m4a" and (len(content) < 12 or content[4:8] != b"ftyp"):
        raise AppError(415, "invalid_source_content", "The uploaded file is not a valid M4A.")
    user_dir = UPLOAD_DIR / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}{extension}"
    (user_dir / name).write_bytes(content)
    return {"path": f"/uploads/{user.id}/{name}", "filename": name, "media_type": file.content_type}


@router.post("/uploads/videos", status_code=201)
async def upload_source_video(user: CurrentUser, file: UploadFile = File(...)) -> dict:
    extension = ALLOWED_VIDEO_TYPES.get(file.content_type or "")
    if not extension:
        raise AppError(415, "unsupported_video_type", "Only MP4, MOV and WebM videos are supported.")
    content = await file.read(MAX_VIDEO_BYTES + 1)
    if not content or len(content) > MAX_VIDEO_BYTES:
        raise AppError(413, "invalid_video_size", "Video must be between 1 byte and 100 MB.")
    if extension in {".mp4", ".mov"} and (len(content) < 12 or content[4:8] != b"ftyp"):
        raise AppError(415, "invalid_video_content", "The uploaded file is not a valid MP4 or MOV.")
    if extension == ".webm" and not content.startswith(b"\x1aE\xdf\xa3"):
        raise AppError(415, "invalid_video_content", "The uploaded file is not a valid WebM.")
    user_dir = UPLOAD_DIR / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}{extension}"
    (user_dir / name).write_bytes(content)
    return {
        "path": f"/uploads/{user.id}/{name}",
        "filename": name,
        "media_type": file.content_type,
        "size_bytes": len(content),
    }


@router.get("/uploads/images/{filename}")
def get_uploaded_image(filename: str, user: CurrentUser) -> FileResponse:
    if Path(filename).name != filename:
        raise AppError(404, "image_not_found", "Image not found.")
    image_path = UPLOAD_DIR / str(user.id) / filename
    if not image_path.is_file() or image_path.suffix.lower() not in set(ALLOWED_IMAGE_TYPES.values()):
        raise AppError(404, "image_not_found", "Image not found.")
    return FileResponse(image_path)


VIDEO_MEDIA_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
AUDIO_MEDIA_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}


@router.get("/uploads/files/{filename}")
def get_uploaded_media(filename: str, user: CurrentUser) -> FileResponse:
    """素材库预览：视频与音频按后缀给 media_type，浏览器可以直接播。"""
    if Path(filename).name != filename:
        raise AppError(404, "asset_not_found", "Asset not found.")
    path = UPLOAD_DIR / str(user.id) / filename
    media_type = VIDEO_MEDIA_TYPES.get(path.suffix.lower()) or AUDIO_MEDIA_TYPES.get(path.suffix.lower())
    if not path.is_file() or media_type is None:
        raise AppError(404, "asset_not_found", "Asset not found.")
    return FileResponse(path, media_type=media_type)


@router.get("/avatars")
def avatars(_user: CurrentUser) -> dict:
    return {"mode": "demo", "items": [
        {"id": "avatar-1", "name": "Avery", "description": "Professional presenter"},
        {"id": "avatar-2", "name": "Jordan", "description": "Friendly presenter"},
        {"id": "avatar-3", "name": "Morgan", "description": "Product specialist"},
    ]}


@router.post("/avatar-jobs", status_code=202)
def submit_avatar_job(
    payload: AvatarJobInput, user: CurrentUser,
    db: Session = Depends(get_db), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    request_key = idempotency_key or uuid4().hex
    if len(request_key) > 100:
        raise AppError(422, "invalid_idempotency_key", "Idempotency-Key must be at most 100 characters.")
    existing = db.scalar(
        select(AIJob).where(AIJob.user_id == user.id, AIJob.request_key == request_key)
    )
    if existing is not None:
        return row_dict(existing)

    if not payload.consent:
        raise AppError(422, "consent_required", "Please confirm you are authorised to use this video and voice.")

    video_file = user_upload_path(user.id, payload.video_path, VIDEO_SUFFIXES, "video_asset_not_found")
    if payload.video_duration_ms is not None and not (2000 <= payload.video_duration_ms <= 60_000):
        raise AppError(422, "invalid_video_duration", "Video must be between 2 and 60 seconds.")

    audio_uri: str | None = None
    if payload.mode == "audio":
        if not payload.audio_path:
            raise AppError(422, "audio_required", "Please upload an audio track or switch to script mode.")
        user_upload_path(user.id, payload.audio_path, AUDIO_SUFFIXES, "audio_asset_not_found")
        audio_uri = payload.audio_path
        script_text = ""
    else:
        if not getattr(digital_human_provider, "supports_script", True):
            raise AppError(
                422,
                "script_mode_unavailable",
                "The active lip-sync workflow only accepts an uploaded audio track.",
            )
        script_text = (payload.script or "").strip()
        if len(script_text) < 10:
            raise AppError(422, "script_required", "Script must be at least 10 characters.")

    input_data = {
        "video_path": payload.video_path,
        "video_size_bytes": video_file.stat().st_size,
        "video_duration_ms": payload.video_duration_ms,
        "mode": payload.mode,
        "script": script_text,
        "audio_path": audio_uri,
        "audio_name": payload.audio_name.strip() if payload.audio_name else None,
        "aspect_ratio": payload.aspect_ratio,
        "consent": True,
        "avatar": "uploaded",
    }
    job = create_avatar_job(db, user.id, input_data, request_key)
    try:
        dispatch_avatar_job(job.id)
    except Exception as exc:
        logger.exception("Could not enqueue digital-human task job_id=%s", job.id)
        job.status = "failed"
        job.current_step = "queue_dispatch"
        job.error = "Task queue is unavailable; credits have been refunded."
        job.completed_at = datetime.now(timezone.utc)
        record_step(job, "queue_dispatch", job.progress, "failed")
        BillingService(db).refund(
            user.id,
            job.credits_charged,
            "avatar_queue_failure_refund",
            f"job:{job.id}:{job.request_key[-12:]}:refund",
        )
        db.commit()
        raise AppError(503, "task_queue_unavailable", "Task queue is unavailable; credits were refunded.") from exc
    return row_dict(job)


@router.get("/avatar-jobs/{job_id}/video")
def download_avatar_video(job_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> FileResponse:
    job = db.scalar(select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id))
    if job is None or not job.result_url:
        raise AppError(404, "video_not_found", "No generated video is available for this task.")
    path = VIDEO_STORAGE.resolve(user.id, job_id)
    if not path.is_file():
        raise AppError(404, "video_not_found", "Generated video file was not found.")
    media_type = "video/webm" if path.suffix.lower() == ".webm" else "video/mp4"
    return FileResponse(path, media_type=media_type, filename=f"avatar-{job_id}{path.suffix.lower()}")


@router.get("/avatar-jobs")
def avatar_jobs(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(AIJob).where(AIJob.user_id == user.id, AIJob.kind == "avatar").order_by(AIJob.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/providers")
def providers(_user: CurrentUser) -> dict:
    return provider_status()


# ---------------------------------------------------------------- AI Apps
@router.get("/ai-apps")
def ai_apps(_user: CurrentUser) -> dict:
    return {"items": ai_app_catalog()}


@router.post("/ai-apps/{app_id}/run", status_code=202)
def run_ai_app(
    app_id: str,
    payload: AIAppRunInput,
    user: CurrentUser,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    try:
        app = resolve_ai_app(app_id)
    except KeyError as exc:
        raise AppError(404, "ai_app_not_found", "No such AI app.") from exc

    request_key = idempotency_key or uuid4().hex
    existing = db.scalar(select(AIJob).where(AIJob.user_id == user.id, AIJob.request_key == request_key))
    if existing is not None:
        return row_dict(existing)

    if app["output_kind"] == "video" and not payload.consent:
        raise AppError(422, "consent_required", "请先确认你拥有这些素材的使用授权。")

    values: dict[str, str] = {}
    for field in app["fields"]:
        raw = str(payload.values.get(field["key"]) or "").strip()
        if not raw:
            if field["required"]:
                raise AppError(422, "field_required", f"缺少必填项：{field['label']}")
            raw = str(field.get("default") or "")
            if not raw:
                continue
            values[field["key"]] = raw
            continue
        if field["type"] == "image":
            user_upload_path(user.id, raw, {".jpg", ".jpeg", ".png", ".webp"}, "image_asset_not_found")
        elif field["type"] == "audio":
            user_upload_path(user.id, raw, AUDIO_SUFFIXES, "audio_asset_not_found")
        elif len(raw) > 6000:
            raise AppError(422, "text_too_long", f"{field['label']} 最多 6000 字。")
        values[field["key"]] = raw

    job = create_ai_app_job(db, user.id, app, values, request_key)
    active = db.scalar(
        select(AIJob)
        .where(
            AIJob.user_id == user.id,
            AIJob.kind == "ai_app",
            AIJob.status.in_(("queued", "processing")),
            AIJob.id != job.id,
        )
        .order_by(AIJob.id.asc())
    )
    if active is not None:
        # RunningHub 同一账号同时只能跑一个任务（并发超了报 421），本地先排队，
        # 前一个结束会自动派发，避免用户一连点两次就白扣点。
        job.current_step = "local_queue"
        db.commit()
        db.refresh(job)
        return row_dict(job)

    try:
        dispatch_ai_app_job(job.id)
    except Exception as exc:
        logger.exception("Could not enqueue ai-app job_id=%s", job.id)
        job.status = "failed"
        job.current_step = "queue_dispatch"
        job.error = "任务队列不可用，点数已退回。"
        job.completed_at = datetime.now(timezone.utc)
        BillingService(db).refund(
            user.id, job.credits_charged, "ai_app_queue_failure_refund",
            f"job:{job.id}:{job.request_key[-12:]}:refund",
        )
        db.commit()
        raise AppError(503, "task_queue_unavailable", "任务队列不可用，点数已退回。") from exc
    return row_dict(job)


@router.get("/ai-apps/jobs")
def ai_app_jobs(user: CurrentUser, app_id: str | None = None, db: Session = Depends(get_db)) -> dict:
    query = select(AIJob).where(AIJob.user_id == user.id, AIJob.kind == "ai_app")
    rows = db.scalars(query.order_by(AIJob.id.desc()).limit(40)).all()
    items = [row_dict(row) for row in rows]
    if app_id:
        items = [item for item in items if (item.get("input_data") or {}).get("app_id") == app_id]
    return {"items": items[:20]}


@router.get("/ai-apps/jobs/{job_id}")
def ai_app_job(job_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    """单条 AI 应用任务：详情页预览器按 id 拉取成片与上架信息。"""
    job = db.scalar(
        select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id, AIJob.kind == "ai_app")
    )
    if job is None:
        raise AppError(404, "job_not_found", "任务不存在或不属于当前账号。")
    return {"item": row_dict(job)}


@router.put("/ai-apps/jobs/{job_id}/listing")
def save_ai_app_listing(
    job_id: int,
    payload: DetailListingInput,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    """保存详情页预览器里的上架信息（标题、价格、库存、颜色）。"""
    job = db.scalar(
        select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id, AIJob.kind == "ai_app")
    )
    if job is None:
        raise AppError(404, "job_not_found", "任务不存在或不属于当前账号。")
    data = dict(job.input_data or {})
    data["listing"] = payload.model_dump()
    job.input_data = data
    job.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return {"item": row_dict(job)}


SHOP_COUPON_CODE = "SHOP30"
SHOP_COUPON_DISCOUNT = 30.0
SHOP_COUPON_MIN = 199.0


def _shop_line(job: AIJob, color: str, qty: int) -> dict:
    """以服务端保存的上架信息为准计算价格，避免前端改价。"""
    listing = (job.input_data or {}).get("listing") or {}
    price = float(listing.get("price") or 0)
    if price <= 0:
        raise AppError(422, "price_missing", "这件商品还没有设置售价。")
    stock = int(listing.get("stock") or 0)
    if qty > stock:
        raise AppError(422, "out_of_stock", f"库存只剩 {stock} 件。")
    colors = [item for item in listing.get("colors") or [] if isinstance(item, dict)]
    names = [str(item.get("name") or "") for item in colors]
    if names and color and color not in names:
        raise AppError(422, "sku_not_found", "所选颜色已失效，请刷新后重选。")
    chosen = next((item for item in colors if item.get("name") == color), None)
    files = [item for item in (job.result or {}).get("files") or [] if item.get("kind") == "image"]
    hidden = set(listing.get("hidden_images") or [])
    visible = [item for item in files if item.get("name") not in hidden] or files
    image = str((chosen or {}).get("image") or (visible[0].get("name") if visible else ""))
    return {
        "job_id": job.id,
        "title": str(listing.get("title") or "AI 生成商品"),
        "brand": str(listing.get("brand") or ""),
        "color": color or (names[0] if names else "默认"),
        "image": image,
        "price": price,
        "qty": qty,
    }


@router.post("/shop/orders", status_code=201)
def create_shop_order(payload: ShopOrderCreate, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    """购物车结算：从任务的上架信息重新计算价格、优惠和总额，然后落库。"""
    grouped: dict[tuple[int, str], int] = {}
    for item in payload.items:
        key = (item.job_id, item.color)
        grouped[key] = grouped.get(key, 0) + item.qty
    lines: list[dict] = []
    for (job_id, color), qty in grouped.items():
        job = db.scalar(
            select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id, AIJob.kind == "ai_app")
        )
        if job is None or job.status != "succeeded":
            raise AppError(422, "job_not_orderable", "有商品不在可售状态，请返回重新生成。")
        lines.append(_shop_line(job, color, qty))
    subtotal = round(sum(line["price"] * line["qty"] for line in lines), 2)
    discount = 0.0
    coupon = payload.coupon if payload.coupon == SHOP_COUPON_CODE else None
    if coupon and subtotal >= SHOP_COUPON_MIN:
        discount = SHOP_COUPON_DISCOUNT
    total = round(max(subtotal - discount, 0), 2)
    now = datetime.now(timezone.utc)
    title = lines[0]["title"] + (f" 等 {len(lines)} 件" if len(lines) > 1 else "")
    order = ShopOrder(
        user_id=user.id,
        order_no=f"TY{now:%Y%m%d}{uuid4().hex[:8].upper()}",
        title=title,
        items=lines,
        address=payload.address.model_dump(),
        subtotal=subtotal,
        discount=discount,
        total=total,
        coupon=coupon,
        status="待发货",
        created_at=now,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    logger.info("Shop order created id=%s total=%s user=%s", order.id, order.total, user.id)
    return {"item": row_dict(order)}


@router.get("/shop/orders")
def list_shop_orders(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(
        select(ShopOrder).where(ShopOrder.user_id == user.id).order_by(ShopOrder.id.desc()).limit(30)
    ).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/ai-apps/jobs/{job_id}/files/{name}")
def ai_app_file(job_id: int, name: str, user: CurrentUser, db: Session = Depends(get_db)) -> FileResponse:
    job = db.scalar(select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id))
    if job is None or not job.result:
        raise AppError(404, "file_not_found", "No generated file for this task.")
    app_id = str((job.input_data or {}).get("app_id") or "")
    try:
        path = resolve_output(user.id, app_id, job_id, name)
    except FileNotFoundError as exc:
        raise AppError(404, "file_not_found", "Generated file was not found.") from exc
    suffix = path.suffix.lower()
    media_type = {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(suffix, "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=f"{app_id}-{job_id}-{name}")


@router.post("/product-images/analyze")
def analyze_product_images(payload: ProductImageAnalyzeInput, user: CurrentUser) -> dict:
    facts: dict[str, str] = {}
    notes: list[str] = []
    analyzed = 0
    for uri in payload.image_paths[:MAX_PRODUCT_IMAGES]:
        path = SOURCE_STORAGE.resolve(user.id, uri)
        if path is None:
            continue
        result = call_provider(multimodal_provider, multimodal_provider.understand_image, str(path))
        for key, value in result.get("facts", {}).items():
            facts[str(key)] = str(value)
        notes.extend(str(note) for note in result.get("source_notes", []))
        analyzed += 1
    if not facts:
        raise AppError(422, "no_image_facts", "No usable product facts were detected in the images.")
    return {
        "facts": facts,
        "source_notes": notes,
        "provider": getattr(multimodal_provider, "name", "unknown"),
        "analyzed_images": analyzed,
    }


@router.get("/avatar-jobs/{job_id}")
def avatar_job(job_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    job = db.scalar(select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id))
    if job is None:
        raise AppError(404, "job_not_found", "Task not found.")
    return row_dict(job)


@router.get("/tasks")
def list_tasks(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(
        select(AIJob).where(AIJob.user_id == user.id).order_by(AIJob.id.desc())
    ).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/tasks/{job_id}")
def get_task(job_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    job = db.scalar(select(AIJob).where(AIJob.id == job_id, AIJob.user_id == user.id))
    if job is None:
        raise AppError(404, "task_not_found", "Task not found.")
    return row_dict(job)


@router.post("/product-pages", status_code=201, response_model=None)
def create_product_page(
    payload: ProductInput, user: CurrentUser, db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    request_key = idempotency_key or uuid4().hex
    if len(request_key) > 100:
        raise AppError(422, "invalid_idempotency_key", "Idempotency-Key must be at most 100 characters.")
    existing = db.scalar(
        select(ProductPage).where(ProductPage.user_id == user.id, ProductPage.request_key == request_key)
    )
    if existing is not None:
        return row_dict(existing)
    product = product_payload(payload)
    media_files = []
    for image_uri in product["image_paths"]:
        image = SOURCE_STORAGE.resolve(user.id, image_uri)
        if image is not None:
            media_files.append({"path": str(image)})
    for source_uri in product.get("source_paths", []):
        source = SOURCE_STORAGE.resolve(user.id, source_uri)
        if source is not None:
            media_files.append({"path": str(source)})
    page = generate_product_page(db, user.id, product, request_key, media_files)
    ProductPageOutput.model_validate(page.data)
    return row_dict(page)


@router.post("/product-page-jobs", status_code=202)
def submit_product_page_job(
    payload: ProductInput,
    user: CurrentUser,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    request_key = idempotency_key or uuid4().hex
    if len(request_key) > 100:
        raise AppError(422, "invalid_idempotency_key", "Idempotency-Key must be at most 100 characters.")
    workflow = ProductPageWorkflow()
    job, created = workflow.enqueue(db, user.id, product_payload(payload), request_key)
    if created:
        try:
            dispatch_product_page_job(job.id)
        except Exception as exc:
            logger.exception("Could not enqueue product page task job_id=%s", job.id)
            job.status = "failed"
            job.current_step = "queue_dispatch"
            job.error = "Task queue is unavailable; credits have been refunded."
            job.completed_at = datetime.now(timezone.utc)
            record_step(job, "queue_dispatch", job.progress, "failed")
            BillingService(db).refund(
                user.id,
                job.credits_charged,
                "product_page_queue_failure_refund",
                f"job:{job.id}:{job.request_key[-12:]}:refund",
            )
            db.commit()
            raise AppError(
                503, "task_queue_unavailable", "Task queue is unavailable; credits were refunded."
            ) from exc
    return row_dict(job)


@router.get("/product-pages")
def product_pages(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(ProductPage).where(ProductPage.user_id == user.id).order_by(ProductPage.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/product-pages/{page_id}")
def product_page(page_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    page = db.scalar(select(ProductPage).where(ProductPage.id == page_id, ProductPage.user_id == user.id))
    if page is None:
        raise AppError(404, "page_not_found", "Product page not found.")
    return row_dict(page)


@router.put("/product-pages/{page_id}")
def update_product_page(page_id: int, payload: ProductPageUpdate, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    page = db.scalar(select(ProductPage).where(ProductPage.id == page_id, ProductPage.user_id == user.id))
    if page is None:
        raise AppError(404, "page_not_found", "Product page not found.")
    ProductPageOutput.model_validate(payload.data)
    db.add(ProductPageVersion(page_id=page.id, data=page.data, created_at=page.updated_at))
    page.title, page.data, page.theme = payload.title, payload.data.model_dump(), payload.theme
    page.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    db.commit()
    return row_dict(page)


@router.get("/product-pages/{page_id}/versions")
def product_page_versions(page_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    page = db.scalar(select(ProductPage).where(ProductPage.id == page_id, ProductPage.user_id == user.id))
    if page is None:
        raise AppError(404, "page_not_found", "Product page not found.")
    rows = db.scalars(select(ProductPageVersion).where(ProductPageVersion.page_id == page_id).order_by(ProductPageVersion.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/product-pages/{page_id}/export.html", response_class=HTMLResponse)
def export_product_page(
    page_id: int, request: Request, user: CurrentUser, db: Session = Depends(get_db)
) -> HTMLResponse:
    page = db.scalar(select(ProductPage).where(ProductPage.id == page_id, ProductPage.user_id == user.id))
    if page is None:
        raise AppError(404, "page_not_found", "Product page not found.")
    images: list[str] = []
    for image_uri in page.image_paths or ([page.image_path] if page.image_path else []):
        try:
            resolved = SOURCE_STORAGE.resolve(user.id, image_uri)
        except AppError:
            continue
        if resolved is not None:
            images.append(str(resolved))
    html = ProductPageRenderer().render_html(
        ProductPageOutput.model_validate(page.data), page.theme, images=images, embed_images=True
    )
    disposition = "inline" if request.query_params.get("inline") else "attachment"
    return HTMLResponse(
        html, headers={"Content-Disposition": f'{disposition}; filename="product-{page.id}.html"'}
    )


@router.get("/page-templates")
def page_templates(_user: CurrentUser) -> dict:
    """详情页模板库：版式 + 配色，前端用来做模板选择器。"""
    from app.services.product_page_templates import catalog

    return {"items": catalog()}


@router.get("/products")
def list_products(
    user: CurrentUser,
    db: Session = Depends(get_db),
    status: str = "all",
) -> dict:
    from app.models.product import Product

    query = select(Product).where(Product.user_id == user.id)
    if status in {"draft", "ready", "archived"}:
        query = query.where(Product.status == status)
    else:
        query = query.where(Product.status != "archived")
    rows = db.scalars(query.order_by(Product.updated_at.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.post("/products", status_code=201)
def create_product(
    payload: ProductLibraryInput, user: CurrentUser, db: Session = Depends(get_db)
) -> dict:
    from app.models.product import Product

    for uri in payload.image_paths:
        SOURCE_STORAGE.resolve(user.id, uri)  # 校验图片归属，不存在会抛 422
    now = datetime.now(timezone.utc)
    row = Product(
        user_id=user.id,
        name=payload.name.strip(),
        price=payload.price.strip(),
        brand=payload.brand.strip(),
        category=payload.category.strip(),
        selling_points=[point.strip() for point in payload.selling_points if point.strip()],
        specifications=payload.specifications,
        notes=payload.notes,
        theme=payload.theme,
        image_paths=list(payload.image_paths),
        status=payload.status,
        page_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row_dict(row)


@router.post("/products/{product_id}")
def update_product(
    product_id: int,
    payload: ProductLibraryInput,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    from app.models.product import Product

    row = db.scalar(select(Product).where(Product.id == product_id, Product.user_id == user.id))
    if row is None:
        raise AppError(404, "product_not_found", "Product not found.")
    for uri in payload.image_paths:
        SOURCE_STORAGE.resolve(user.id, uri)
    row.name = payload.name.strip()
    row.price = payload.price.strip()
    row.brand = payload.brand.strip()
    row.category = payload.category.strip()
    row.selling_points = [point.strip() for point in payload.selling_points if point.strip()]
    row.specifications = payload.specifications
    row.notes = payload.notes
    row.theme = payload.theme
    row.image_paths = list(payload.image_paths)
    row.status = payload.status
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return row_dict(row)


@router.post("/products/{product_id}/archive")
def archive_product(product_id: int, user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    from app.models.product import Product

    row = db.scalar(select(Product).where(Product.id == product_id, Product.user_id == user.id))
    if row is None:
        raise AppError(404, "product_not_found", "Product not found.")
    row.status = "archived"
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return row_dict(row)


@router.get("/assets")
def list_assets(user: CurrentUser) -> dict:
    """素材库：直接扫描当前账号的上传目录，按时间倒序返回。"""
    directory = UPLOAD_DIR / str(user.id)
    if not directory.is_dir():
        return {"items": []}
    items = []
    for path in directory.iterdir():
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        kind = (
            "image" if suffix in {".jpg", ".jpeg", ".png", ".webp"}
            else "video" if suffix in VIDEO_SUFFIXES
            else "audio" if suffix in AUDIO_SUFFIXES
            else None
        )
        if kind is None:
            continue
        stat = path.stat()
        items.append(
            {
                "name": path.name,
                "kind": kind,
                "url": (
                    f"/api/v1/uploads/images/{path.name}"
                    if kind == "image"
                    else f"/api/v1/uploads/files/{path.name}"
                ),
                "size": stat.st_size,
                "updated_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return {"items": items}


@router.post("/assets/delete")
def delete_asset(payload: dict, user: CurrentUser) -> dict:
    name = str(payload.get("name") or "")
    if not name or Path(name).name != name:
        raise AppError(422, "invalid_asset", "The asset name is invalid.")
    path = UPLOAD_DIR / str(user.id) / name
    if not path.is_file():
        raise AppError(404, "asset_not_found", "The asset was not found.")
    path.unlink()
    return {"deleted": name}


@router.get("/stats/overview")
def stats_overview(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    """总览看板：余额、任务量、成功率、最近任务，全部从现有表聚合，不新增统计表。"""
    from datetime import timedelta

    account = BillingService(db).account(user.id)
    db.commit()
    jobs = db.scalars(select(AIJob).where(AIJob.user_id == user.id).order_by(AIJob.id.desc())).all()
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)

    def aware(value: datetime | None) -> datetime | None:
        """sqlite 存的是 naive 时间，统一补成 UTC 再比较，避免两套时间戳混用报错。"""
        if value is None:
            return None
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    finished = [job for job in jobs if job.status in {"succeeded", "failed"}]
    succeeded = [job for job in finished if job.status == "succeeded"]
    recent_week = [job for job in jobs if (aware(job.created_at) or week_ago) >= week_ago]
    pages = db.scalars(select(ProductPage).where(ProductPage.user_id == user.id)).all()
    from app.models.product import Product

    products = db.scalars(
        select(Product).where(Product.user_id == user.id, Product.status != "archived")
    ).all()
    success_rate = round(len(succeeded) / len(finished) * 100) if finished else 0
    recent = []
    for job in jobs[:5]:
        row = row_dict(job)
        stamp = aware(job.created_at)
        row["created_at"] = stamp.isoformat() if stamp else None
        recent.append(row)
    return {
        "balance": account.balance,
        "jobs_total": len(jobs),
        "jobs_week": len(recent_week),
        "success_rate": success_rate,
        "pages_total": len(pages),
        "products_total": len(products),
        "avatar_jobs": len([job for job in jobs if job.kind == "avatar"]),
        "recent_jobs": recent,
    }


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise AppError(403, "admin_required", "Administrator access is required.")
    return user


@router.get("/admin/users")
def admin_users(_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(User).order_by(User.id.desc())).all()
    return {"items": [{"id": row.id, "email": row.email, "role": row.role, "created_at": row.created_at} for row in rows]}


@router.get("/admin/orders")
def admin_orders(_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Order).order_by(Order.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/admin/ledger")
def admin_ledger(_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(CreditLedger).order_by(CreditLedger.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}


@router.get("/admin/jobs")
def admin_jobs(_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(AIJob).order_by(AIJob.id.desc())).all()
    return {"items": [row_dict(row) for row in rows]}

