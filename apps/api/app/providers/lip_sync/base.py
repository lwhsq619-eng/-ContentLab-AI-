from typing import Protocol


class LipSyncProvider(Protocol):
    name: str
    timeout_seconds: int

    def synchronize(self, audio: bytes, avatar_id: str, aspect_ratio: str) -> bytes:
        ...
