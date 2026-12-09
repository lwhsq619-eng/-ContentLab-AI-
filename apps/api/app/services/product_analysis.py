from pathlib import Path
from collections.abc import Callable

from app.providers.asr.base import ASRProvider
from app.providers.llm.base import LLMProvider
from app.providers.multimodal.base import MultimodalProvider
from app.providers.timeout import call_provider
from app.schemas.business import ProductPageSchema
from app.providers.errors import ProviderError


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg"}
DOCUMENT_SUFFIXES = {".txt", ".pdf"}


class ProductAnalysisService:
    def __init__(
        self,
        multimodal: MultimodalProvider,
        llm: LLMProvider,
        asr: ASRProvider,
    ) -> None:
        self.multimodal = multimodal
        self.llm = llm
        self.asr = asr

    def analyze(
        self,
        product: dict,
        media_files: list[dict] | None = None,
        on_step: Callable[[str, int], None] | None = None,
    ) -> ProductPageSchema:
        facts: dict[str, str] = {
            "name": product["name"],
            "price": product["price"],
            "selling_points": " | ".join(product["selling_points"]),
        }
        if product.get("specifications"):
            facts["specifications"] = product["specifications"]
        source_notes: list[str] = ["商家填写字段为商家自述信息，未经平台独立核实。"]
        if product.get("source_text"):
            facts["merchant_source_text"] = product["source_text"]

        images = [item for item in (media_files or []) if Path(item["path"]).suffix.lower() in IMAGE_SUFFIXES]
        image_count = len(images)
        analyzed_images = 0
        for source in media_files or []:
            source_path = source["path"]
            suffix = Path(source_path).suffix.lower()
            if suffix in IMAGE_SUFFIXES:
                analyzed_images += 1
                understood = call_provider(self.multimodal, self.multimodal.understand_image, source_path)
                for key, value in understood.get("facts", {}).items():
                    text = str(value).strip()
                    if not text:
                        continue
                    fact_key = str(key)
                    if fact_key in facts and facts[fact_key]:
                        facts[f"{fact_key}_{analyzed_images}"] = text
                    else:
                        facts[fact_key] = text
                source_notes.extend(str(note) for note in understood.get("source_notes", []))
                if on_step is not None and image_count:
                    on_step(f"image_{analyzed_images}_of_{image_count}", 20 + int(25 * analyzed_images / image_count))
            elif suffix in DOCUMENT_SUFFIXES:
                if suffix == ".txt":
                    text = Path(source_path).read_text(encoding="utf-8")
                else:
                    text = Path(source_path).read_bytes()
                document_result = call_provider(
                    self.multimodal, self.multimodal.understand_document, text[:20000]
                )
                facts.update({str(key): str(value) for key, value in document_result.get("facts", {}).items()})
                source_notes.extend(document_result.get("source_notes", []))
            elif suffix in AUDIO_SUFFIXES:
                if self.multimodal.supports_audio:
                    audio_result = call_provider(self.multimodal, self.multimodal.understand_audio, source_path)
                    facts.update({str(key): str(value) for key, value in audio_result.get("facts", {}).items()})
                    source_notes.extend(audio_result.get("source_notes", []))
                else:
                    transcript = call_provider(self.asr, self.asr.transcribe, source_path)
                    if transcript:
                        facts["audio_transcript"] = transcript
                        source_notes.append(f"音频由 {self.asr.name} 转写。")
            else:
                raise ValueError(f"Unsupported product source type: {suffix or 'unknown'}")

        facts["image_count"] = str(image_count)
        if on_step is not None:
            on_step("multimodal_understanding", 48)
        generated = call_provider(
            self.llm,
            self.llm.analyze_and_write_product_page,
            facts,
            source_notes,
        )
        try:
            return ProductPageSchema.model_validate(generated)
        except Exception as exc:
            raise ProviderError(
                self.llm.name, "LLM output failed ProductPageSchema validation.", retryable=False
            ) from exc
