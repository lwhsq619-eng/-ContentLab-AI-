from datetime import datetime, timezone
import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_job import AIJob
from app.providers.errors import ProviderError
from app.services.billing_service import BillingService
from app.services.costs import AVATAR_COST, MAX_PROVIDER_ATTEMPTS
from app.workflows.digital_human.workflow import DigitalHumanWorkflow
from app.workflows.task_state import record_step

logger = logging.getLogger(__name__)


def _ledger_key(job: AIJob, action: str) -> str:
    # 带上 request_key 片段，避免自增 id 被回收后与历史流水撞车
    return f"job:{job.id}:{job.request_key[-12:]}:{action}"


def create_avatar_job(db: Session, user_id: int, payload: dict, request_key: str) -> AIJob:
    now = datetime.now(timezone.utc)
    script = (payload.get("script") or "").strip()
    audio_path = payload.get("audio_path") or ""
    audio_name = (payload.get("audio_name") or "").strip() or audio_path.rsplit("/", 1)[-1]
    prompt = script or f"音频驱动口播 · {audio_name or '上传音频'}"
    job = AIJob(
        user_id=user_id, request_key=request_key, kind="avatar", status="queued", prompt=prompt,
        input_data=payload, credits_charged=AVATAR_COST, progress=0, steps=[],
        created_at=now, updated_at=now,
    )
    db.add(job)
    db.flush()
    BillingService(db).spend(user_id, AVATAR_COST, "avatar_generation", _ledger_key(job, "spend"))
    db.commit()
    db.refresh(job)
    return job


def run_avatar_job(job_id: int, db_factory, workflow: DigitalHumanWorkflow | None = None) -> None:
    db = db_factory()
    try:
        job = db.get(AIJob, job_id)
        if job is None or job.status != "queued":
            return
        job_id = job.id
        job.status = "processing"
        job.started_at = datetime.now(timezone.utc)
        workflow = workflow or DigitalHumanWorkflow()
        job.provider = workflow.provider.name
        record_step(job, "started", 5)
        job.updated_at = datetime.now(timezone.utc)
        db.commit()

        def report_progress(percent: int, stage: str) -> None:
            """供应商在后台线程里回调：单独开一个 session 落库，前端每 3 秒就能看到数字在动。"""
            session = db_factory()
            try:
                current = session.get(AIJob, job_id)
                if current is None or current.status not in ("queued", "processing"):
                    return
                current.progress = max(int(current.progress or 0), min(int(percent), 99))
                current.updated_at = datetime.now(timezone.utc)
                record_step(current, stage, current.progress, "running", workflow.provider.name)
                session.commit()
            except Exception:  # noqa: BLE001 进度写库失败不能影响出片
                logger.warning("progress update failed job_id=%s", job_id, exc_info=True)
            finally:
                session.close()

        for attempt in range(1, MAX_PROVIDER_ATTEMPTS + 1):
            job = db.get(AIJob, job_id)
            job.attempt_count = attempt
            try:
                job.result = workflow.execute(job, progress=report_progress)
                job.status = "succeeded"
                job.completed_at = datetime.now(timezone.utc)
                record_step(job, "completed", 100)
                if (job.result or {}).get("mode") == "demo":
                    # 演示供应商跑通流程但没有成片：这条任务不收费，当场原额退回
                    BillingService(db).refund(
                        job.user_id,
                        job.credits_charged,
                        "avatar_demo_refund",
                        _ledger_key(job, "refund"),
                    )
                    job.result = {
                        **(job.result or {}),
                        "demo_refunded": True,
                        "notice": "演示模式：没有接入真实口型模型，本次未扣点，点数已退回。",
                    }
                    record_step(job, "demo_refund", 100, detail="credits refunded")
                db.commit()
                return
            except ProviderError as exc:
                logger.warning(
                    "AI workflow provider failure job_id=%s provider=%s attempt=%s retryable=%s",
                    job_id, exc.provider, attempt, exc.retryable,
                )
                if exc.retryable and attempt < MAX_PROVIDER_ATTEMPTS:
                    record_step(job, "provider_retry", min(80, 20 * attempt), "retrying", exc.provider)
                    db.commit()
                    time.sleep(min(2 ** (attempt - 1), 2))
                    continue
                _fail_and_refund(db, job, str(exc))
                return
            except Exception as exc:
                logger.exception("AI workflow failed job_id=%s attempt=%s", job_id, attempt)
                if attempt < MAX_PROVIDER_ATTEMPTS:
                    record_step(job, "workflow_retry", min(80, 20 * attempt), "retrying", type(exc).__name__)
                    db.commit()
                    time.sleep(min(2 ** (attempt - 1), 2))
                    continue
                _fail_and_refund(db, job, type(exc).__name__)
                return
    finally:
        db.close()


def _fail_and_refund(db: Session, job: AIJob, reason: str) -> None:
    job.status = "failed"
    detail = _human_reason(reason)
    job.error = "本次没有生成成功，点数已原额退回。"
    if detail:
        job.error = f"{job.error} 原因：{detail}"
    job.completed_at = datetime.now(timezone.utc)
    record_step(job, "failed", job.progress, "failed", detail[:200])
    BillingService(db).refund(
        job.user_id, job.credits_charged, f"{job.kind}_failure_refund", _ledger_key(job, "refund")
    )
    db.commit()


def recover_ai_app_jobs(db_factory) -> list[int]:
    """服务重启后的收尾：线程已随进程结束，processing 任务一律退款；积压的 queued 重新派发。"""
    db = db_factory()
    queued_ids: list[int] = []
    try:
        rows = db.scalars(
            select(AIJob).where(AIJob.kind == "ai_app", AIJob.status.in_(("queued", "processing")))
        ).all()
        for job in rows:
            if job.status == "processing":
                _fail_and_refund(db, job, "服务重启导致任务中断，点数已原额退回，重新点一次即可。")
            else:
                queued_ids.append(job.id)
        db.commit()
    except Exception:  # noqa: BLE001
        logger.warning("ai-app startup recovery failed", exc_info=True)
    finally:
        db.close()
    return queued_ids


def _human_reason(reason: str) -> str:
    """把给开发看的英文前缀剥掉，只留一句用户能看懂的原因。"""
    text = (reason or "").strip()
    for prefix in (
        "Generation failed after bounded retries. Credits have been refunded. Reason:",
        "Generation failed after bounded retries. Reason:",
        "Generation failed after bounded retries.",
    ):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text[:220]


def generate_product_page(db: Session, user_id: int, payload: dict, request_key: str, media_files=None):
    from app.workflows.product_page.workflow import ProductPageWorkflow

    return ProductPageWorkflow().execute(db, user_id, payload, request_key, media_files=media_files)


# ---------------------------------------------------------------- AI Apps
def create_ai_app_job(db: Session, user_id: int, app: dict, values: dict, request_key: str) -> AIJob:
    """AI App 任务：kind 统一记 ai_app，具体是哪个应用放在 input_data.app_id。"""
    now = datetime.now(timezone.utc)
    payload = {"app_id": app["id"], "app_name": app["name"], "values": values}
    job = AIJob(
        user_id=user_id,
        request_key=request_key,
        kind="ai_app",
        status="queued",
        prompt=f"{app['name']} · {values.get('brief') or values.get('prompt') or '按默认参数'}",
        input_data=payload,
        credits_charged=int(app["cost"]),
        progress=0,
        steps=[],
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    db.flush()
    BillingService(db).spend(user_id, int(app["cost"]), "ai_app_run", _ledger_key(job, "spend"))
    db.commit()
    db.refresh(job)
    return job


def run_ai_app_job(job_id: int, db_factory) -> None:
    from app.core.config import settings
    from app.services.ai_app_catalog import resolve
    from app.services.ai_app_runner import RunningHubAIAppRunner

    db = db_factory()
    job = None
    try:
        job = db.get(AIJob, job_id)
        if job is None or job.status != "queued":
            return
        app = resolve(str((job.input_data or {}).get("app_id")))
        job.status = "processing"
        job.started_at = datetime.now(timezone.utc)
        job.provider = f"runninghub-ai-app:{app['webapp_id']}"
        record_step(job, "started", 5, detail=job.provider)
        db.commit()

        def report_progress(percent: int, stage: str) -> None:
            session = db_factory()
            try:
                current = session.get(AIJob, job_id)
                if current is None or current.status not in ("queued", "processing"):
                    return
                current.progress = max(int(current.progress or 0), min(int(percent), 99))
                current.updated_at = datetime.now(timezone.utc)
                record_step(current, stage, current.progress, "running", current.provider)
                session.commit()
            except Exception:  # noqa: BLE001
                logger.warning("ai-app progress update failed job_id=%s", job_id, exc_info=True)
            finally:
                session.close()

        runner = RunningHubAIAppRunner(
            api_key=settings.runninghub_api_key.get_secret_value(),
            base_url=settings.runninghub_base_url,
        )
        result = runner.run(
            app["id"],
            job.user_id,
            dict((job.input_data or {}).get("values") or {}),
            job_id,
            progress=report_progress,
        )
        db.refresh(job)
        job.result = {
            **(result or {}),
            "notice": "已生成并保存到本机，可在线预览或下载。",
        }
        job.result_url = f"/api/v1/ai-apps/jobs/{job.id}"
        job.status = "succeeded"
        job.completed_at = datetime.now(timezone.utc)
        record_step(job, "completed", 100)
        db.commit()
    except ProviderError as exc:
        logger.warning("ai-app provider failure job_id=%s error=%s", job_id, exc)
        if job is not None:
            _fail_and_refund(db, job, str(exc))
    except Exception as exc:  # noqa: BLE001 兜底：线程里任何异常都不能把任务卡在「排队中」
        logger.exception("ai-app job crashed job_id=%s", job_id)
        if job is not None:
            _fail_and_refund(db, job, type(exc).__name__)
    finally:
        db.close()
