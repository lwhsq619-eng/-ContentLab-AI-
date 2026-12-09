from typing import Protocol


class TTSProvider(Protocol):
    name: str
    timeout_seconds: int

    def synthesize(self, text: str, voice_id: str) -> bytes:
        ...
