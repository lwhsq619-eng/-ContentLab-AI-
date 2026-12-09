from app.models.ai_job import AIJob
from app.providers.digital_human.base import DigitalHumanProvider
from app.providers.registry import digital_human_provider
from app.providers.timeout import call_provider
from app.services.storage.video import LocalVideoStorageService, VideoStorageService
from app.workflows.task_state import record_step


class DigitalHumanWorkflow:
    def __init__(
        self,
        provider: DigitalHumanProvider | None = None,
        storage: VideoStorageService | None = None,
    ) -> None:
        self.provider = provider or digital_human_provider
        self.storage = storage or LocalVideoStorageService()

    def execute(self, job: AIJob, progress=None) -> dict:
        data = job.input_data or {}
        mode = data.get("mode", "script")
        script = data.get("script") or ""
        record_step(job, "source_video", max(job.progress, 8), detail=str(data.get("video_path", "")))
        record_step(job, "pipeline_mode", max(job.progress, 10), detail=self.provider.mode)
        record_step(job, "provider_submission", max(job.progress, 15), "running", self.provider.name)
        if mode == "audio":
            record_step(job, "audio_alignment", 25, "running", self.provider.name)
        elif self.provider.mode == "composed":
            record_step(job, "tts_synthesis", 25, "running", self.provider.name)
        result = call_provider(
            self.provider,
            self.provider.generate_video,
            script,
            str(data.get("avatar", "uploaded")),
            str(data["aspect_ratio"]),
            job.request_key,
            source=data,
            progress=progress,
        )
        if mode == "script" and self.provider.mode == "composed":
            record_step(job, "tts_synthesis", 40, detail=self.provider.name)
        if self.provider.mode == "composed":
            record_step(job, "lip_sync_and_video_composition", 65, detail=self.provider.name)
        else:
            record_step(job, "lip_sync_and_video_composition", 65, detail=self.provider.name)
        record_step(job, "video_generation", 75, detail=result.mode)
        result_url = None
        if result.video_bytes:
            result_url = self.storage.store(
                job.user_id,
                job.id,
                result.video_bytes,
                result.content_type or "",
            )
        record_step(job, "video_storage", 90, detail="stored" if result_url else "no_video_in_demo_mode")
        job.provider = result.provider
        job.result_url = result_url
        return {
            **result.metadata,
            "mode": "demo" if result.demo else "real",
            "provider": result.provider,
            "preview_url": result_url,
            "notice": result.metadata.get("notice", "Video generated."),
        }
