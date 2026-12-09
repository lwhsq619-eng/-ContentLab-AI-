from typing import Protocol


class ASRProvider(Protocol):
    name: str
    timeout_seconds: int

    def transcribe(self, audio_path: str) -> str:
        ...
