from app.core.celery_app import celery_app
from app.core.database import SessionLocal
from app.services.job_service import run_avatar_job
from app.models.ai_job import AIJob
from app.workflows.product_page.workflow import ProductPageWorkflow


@celery_app.task(name="app.tasks.process_avatar_job")
def process_avatar_job(job_id: int) -> None:
    run_avatar_job(job_id, SessionLocal)


@celery_app.task(name="app.tasks.process_product_page_job")
def process_product_page_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.get(AIJob, job_id)
        if job is not None:
            ProductPageWorkflow().run_queued_job(db, job)
    finally:
        db.close()
