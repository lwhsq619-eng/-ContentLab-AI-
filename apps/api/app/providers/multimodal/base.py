from typing import Protocol


class MultimodalProvider(Protocol):
    name: str
    supports_audio: bool
    timeout_seconds: int

    def understand_image(self, image_path: str) -> dict:
        ...

    def understand_document(self, document: str | bytes) -> dict:
        ...

    def understand_audio(self, audio_path: str) -> dict:
        ...
