from app.providers.errors import ProviderNotConfigured


class MockASRProvider:
    name = "mock-asr-demo"
    timeout_seconds = 10

    def transcribe(self, audio_path: str) -> str:
        raise ProviderNotConfigured(self.name, "Speech recognition")
