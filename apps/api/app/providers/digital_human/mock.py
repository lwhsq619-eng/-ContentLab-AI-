from app.providers.digital_human.base import VideoGenerationResult


class MockDigitalHumanProvider:
    """链路跑通但不出片：明确告诉调用方这次没有生成可播放视频。"""

    name = "mock-digital-human-demo"
    mode = "integrated"
    timeout_seconds = 10
    supports_script = True
    background = False  # 即时返回，测试与演示都走同步执行
    supports_audio = True

    def generate_video(
        self,
        script: str,
        avatar_id: str,
        aspect_ratio: str,
        idempotency_key: str,
        source: dict | None = None,
        progress=None,
    ) -> VideoGenerationResult:
        data = source or {}
        return VideoGenerationResult(
            provider=self.name,
            mode="demo",
            video_bytes=None,
            content_type=None,
            metadata={
                "avatar": avatar_id,
                "aspect_ratio": aspect_ratio,
                "script": script,
                "input_mode": data.get("mode", "script"),
                "video_path": data.get("video_path"),
                "audio_path": data.get("audio_path"),
                "video_duration_ms": data.get("video_duration_ms"),
                "preview_url": None,
                "notice": "演示模式：尚未接入真实口型模型，本次不产出可播放视频。",
            },
            demo=True,
        )
