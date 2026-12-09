from app.providers.errors import ProviderNotConfigured


class MockMultimodalProvider:
    """Reports source availability only; it does not claim OCR or vision analysis."""

    name = "mock-multimodal-demo"
    supports_audio = False
    timeout_seconds = 10

    def understand_image(self, image_path: str) -> dict:
        return {
            "facts": {},
            "source_notes": ["Image attached; demo provider does not claim to analyze its visual contents."],
            "mode": "demo",
        }

    def understand_document(self, document: str | bytes) -> dict:
        if isinstance(document, str):
            return {
                "facts": {"document_text": document[:10000]},
                "source_notes": ["UTF-8 text document supplied by the merchant; its claims are not independently verified."],
                "mode": "demo",
            }
        return {
            "facts": {},
            "source_notes": ["PDF received; mock provider does not extract its contents."],
            "mode": "demo",
        }

    def understand_audio(self, audio_path: str) -> dict:
        raise ProviderNotConfigured(self.name, "Audio understanding")
