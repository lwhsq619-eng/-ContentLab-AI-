from datetime import datetime, timezone
from hashlib import sha256
import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.ai_job import AIJob, ProductPage
from app.providers.errors import ProviderError
from app.providers.registry import asr_provider, llm_provider, multimodal_provider
from app.schemas.business import ProductPageSchema
from app.services.billing_service import BillingService
from app.services.product_analysis import ProductAnalysisService
from app.services.product_page_renderer import ProductPageRenderer
from app.services.costs import MAX_PROVIDER_ATTEMPTS, PRODUCT_COST
from app.services.storage.source import LocalSourceStorageService
from app.workflows.task_state import record_step

logger = logging.getLogger(__name__)


class ProductPageWorkflow:
    def __init__(
        self,
        analysis: ProductAnalysisService | None = None,
        renderer: ProductPageRenderer | None = None,
        source_storage: LocalSourceStorageService | None = None,
    ) -> None:
        self.analysis = analysis or ProductAnalysisService(
            multimodal_provider, llm_provider, asr_provider
        )
        self.renderer = renderer or ProductPageRenderer()
        self.source_storage = source_storage or LocalSourceStorageService()

    def execute(
        self,
        db: Session,
        user_id: int,
        product: dict,
        request_key: str,
        media_files: list[dict] | None = None,
    ) -> ProductPage:
        existing = db.scalar(
            select(ProductPage).where(
                ProductPage.user_id == user_id,
                ProductPage.request_key == request_key,
            )
        )
        if existing is not None:
            return existing

        job, _ = self.enqueue(db, user_id, product, request_key)
        if job.status == "succeeded":
            return db.get(ProductPage, job.result["page_id"])
        if job.status != "queued":
            raise AppError(409, "product_workflow_not_runnable", "This product workflow has already completed or failed.")
        return self.run_queued_job(db, job, media_files)

    def enqueue(self, db: Session, user_id: int, product: dict, request_key: str) -> tuple[AIJob, bool]:
        existing = db.scalar(
            select(AIJob).where(
                AIJob.user_id == user_id,
                AIJob.request_key == self._job_request_key(request_key),
            )
        )
        if existing is not None:
            return existing, False
        now = datetime.now(timezone.utc)
        job = AIJob(
            user_id=user_id,
            request_key=self._job_request_key(request_key),
            kind="product_page",
            status="queued",
            prompt=product["name"],
            input_data={**product, "_page_request_key": request_key},
            credits_charged=PRODUCT_COST,
            progress=0,
            steps=[],
            provider=getattr(self.analysis.llm, "name", "unknown"),
            created_at=now,
            updated_at=now,
        )
        db.add(job)
        db.flush()
        BillingService(db).spend(
            user_id, PRODUCT_COST, "product_page_generation", self._ledger_key(job, "spend")
        )
        job.current_step = "queued"
        record_step(job, "queued", 0)
        db.commit()
        db.refresh(job)
        return job, True

    @staticmethod
    def _job_request_key(request_key: str) -> str:
        return f"product:{sha256(request_key.encode()).hexdigest()}"

    @staticmethod
    def _ledger_key(job: AIJob, action: str) -> str:
        # 带上 request_key 片段，避免自增 id 被回收后与历史流水撞车
        return f"job:{job.id}:{job.request_key[-12:]}:{action}"

    def _resolve_media(self, user_id: int, product: dict) -> list[dict]:
        media_files = []
        image_uris = list(product.get("image_paths") or [])
        legacy = product.get("image_path")
        if legacy and legacy not in image_uris:
            image_uris.insert(0, legacy)
        for image_uri in image_uris:
            image = self.source_storage.resolve(user_id, image_uri)
            if image is not None:
                media_files.append({"path": str(image)})
        for source_uri in product.get("source_paths", []):
            source = self.source_storage.resolve(user_id, source_uri)
            if source is not None:
                media_files.append({"path": str(source)})
        return media_files

    def run_queued_job(
        self,
        db: Session,
        job: AIJob,
        media_files: list[dict] | None = None,
    ) -> ProductPage | None:
        if job.status != "queued":
            if job.status == "succeeded" and job.result:
                return db.get(ProductPage, job.result["page_id"])
            return None
        product = job.input_data
        user_id = job.user_id
        request_key = product["_page_request_key"]
        product = {key: value for key, value in product.items() if key != "_page_request_key"}
        now = datetime.now(timezone.utc)
        job.status = "processing"
        job.started_at = now
        record_step(job, "started", 5)
        db.commit()

        try:
            if media_files is None:
                media_files = self._resolve_media(user_id, job.input_data)
            record_step(job, "multimodal_understanding", 20, "running")
            db.commit()
            generated = None
            for attempt in range(1, MAX_PROVIDER_ATTEMPTS + 1):
                try:
                    generated = self.analysis.analyze(
                        product,
                        media_files,
                        on_step=lambda name, progress: self._persist_step(db, job, name, progress),
                    )
                    job.attempt_count = attempt
                    break
                except ProviderError as exc:
                    job.attempt_count = attempt
                    if not exc.retryable or attempt == MAX_PROVIDER_ATTEMPTS:
                        raise
                    logger.warning(
                        "Product page provider retry job_id=%s provider=%s attempt=%s",
                        job.id, exc.provider, attempt,
                    )
                    record_step(job, "provider_retry", min(55, 20 + attempt * 10), "retrying", exc.provider)
                    db.commit()
                    time.sleep(min(2 ** (attempt - 1), 2))
            if generated is None:
                raise ProviderError("product-workflow", "No structured output was returned.", retryable=False)
            job.provider = generated.provider
            record_step(job, "product_analysis_and_copy", 60, detail=generated.provider)
            db.commit()
            validated = ProductPageSchema.model_validate(generated.model_dump())
            record_step(job, "schema_validation", 75)
            db.commit()
            self.renderer.render_html(validated, product["theme"])
            record_step(job, "safe_template_render", 85)
            page = ProductPage(
                user_id=user_id,
                request_key=request_key,
                job_id=job.id,
                title=validated.title,
                data=validated.model_dump(),
                theme=product["theme"],
                image_path=(product.get("image_paths") or [product.get("image_path")] or [None])[0],
                image_paths=product.get("image_paths") or (
                    [product["image_path"]] if product.get("image_path") else None
                ),
                created_at=now,
                updated_at=datetime.now(timezone.utc),
            )
            db.add(page)
            db.flush()
            job.result = {"page_id": page.id, "mode": validated.mode}
            job.status = "succeeded"
            job.completed_at = datetime.now(timezone.utc)
            record_step(job, "persisted", 100)
            db.commit()
            db.refresh(page)
            return page
        except Exception as exc:
            db.rollback()
            failed_job = db.get(AIJob, job.id)
            if failed_job is not None:
                failed_job.status = "failed"
                failed_job.error = "商品页生成失败，点数已原额退回。"
                failed_job.completed_at = datetime.now(timezone.utc)
                failed_job.provider = failed_job.provider or "unknown"
                record_step(failed_job, "failed", failed_job.progress, "failed", type(exc).__name__)
                BillingService(db).refund(
                    user_id,
                    PRODUCT_COST,
                    "product_page_failure_refund",
                    self._ledger_key(job, "refund"),
                )
                db.commit()
            raise AppError(
                502,
                "product_workflow_failed",
                "Product page generation failed; charged credits have been refunded.",
            ) from exc

    @staticmethod
    def _persist_step(db: Session, job: AIJob, name: str, progress: int) -> None:
        record_step(job, name, progress)
        db.commit()
