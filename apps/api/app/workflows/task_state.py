from datetime import datetime, timezone

from app.models.ai_job import AIJob


def record_step(job: AIJob, name: str, progress: int, state: str = "completed", detail: str | None = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    step = {"name": name, "state": state, "at": now}
    if detail:
        step["detail"] = detail
    job.steps = [*job.steps, step]
    job.current_step = name
    job.progress = progress
    job.updated_at = datetime.now(timezone.utc)
