from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VideoGenerationResult:
    provider: str
    mode: str
    video_bytes: bytes | None
    content_type: str | None
    metadata: dict
    demo: bool


class DigitalHumanProvider(Protocol):
    name: str
    mode: str
    timeout_seconds: int

    def generate_video(
        self,
        script: str,
        avatar_id: str,
        aspect_ratio: str,
        idempotency_key: str,
        source: dict | None = None,
        progress=None,
    ) -> VideoGenerationResult:
        ...
