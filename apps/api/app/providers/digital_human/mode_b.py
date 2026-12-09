from app.providers.digital_human.base import VideoGenerationResult
from app.providers.lip_sync.base import LipSyncProvider
from app.providers.tts.base import TTSProvider
from app.providers.timeout import call_provider


class ComposedDigitalHumanProvider:
    """Mode B adapter for independently configured TTS and lip-sync/video providers."""

    name = "composed-digital-human"
    mode = "composed"
    timeout_seconds = 300

    def __init__(self, tts: TTSProvider, lip_sync: LipSyncProvider) -> None:
        self.tts = tts
        self.lip_sync = lip_sync

    def generate_video(
        self,
        script: str,
        avatar_id: str,
        aspect_ratio: str,
        idempotency_key: str,
        source: dict | None = None,
    ) -> VideoGenerationResult:
        data = source or {}
        audio = call_provider(self.tts, self.tts.synthesize, script, voice_id=avatar_id)
        video = call_provider(
            self.lip_sync, self.lip_sync.synchronize, audio, avatar_id, aspect_ratio
        )
        return VideoGenerationResult(
            provider=f"{self.tts.name}+{self.lip_sync.name}",
            mode=self.mode,
            video_bytes=video,
            content_type="video/mp4",
            metadata={
                "avatar": avatar_id,
                "aspect_ratio": aspect_ratio,
                "input_mode": data.get("mode", "script"),
                "video_path": data.get("video_path"),
            },
            demo=False,
        )
