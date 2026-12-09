import base64
from pathlib import Path

from app.providers.errors import ProviderError, ProviderNotConfigured
from app.providers.openai_compat import ChatCompletionsClient, extract_json_object

ALLOWED_FACT_KEYS = (
    "product_name",
    "brand",
    "category",
    "color",
    "material",
    "shape",
    "visible_features",
    "packaging",
    "text_in_image",
    "style",
)

MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

VISION_SYSTEM_PROMPT = """你是电商商品图分析助手。你只描述图片中可以确认的信息，绝不猜测品牌、型号、材质成分、功效、认证或参数。
输出一个 JSON 对象，格式为：
{"facts": {"键": "值"}, "source_notes": ["说明"]}
允许的 facts 键：product_name（图中是什么商品）、brand（仅当图中清晰可见品牌字样）、category、color、material（仅当能辨认）、shape、visible_features（外观、结构、配件）、packaging、text_in_image（图中可读文字，原样摘录）、style。
所有值必须使用简体中文；无法确认就省略该键。source_notes 用中文写 1-3 条，说明你依据的可见特征。
只输出 JSON，不要 Markdown，不要代码块。"""


class DashScopeVisionProvider:
    """Vision adapter for Alibaba Cloud Bailian (Qwen-VL) via its compatible API."""

    supports_audio = False

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = "qwen3-vl-plus",
        timeout_seconds: int = 120,
        client: ChatCompletionsClient | None = None,
    ) -> None:
        self.name = f"dashscope:{model}"
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.client = client or ChatCompletionsClient(
            api_key=api_key, base_url=base_url, timeout_seconds=timeout_seconds
        )

    def understand_image(self, image_path: str) -> dict:
        path = Path(image_path)
        mime = MIME_TYPES.get(path.suffix.lower())
        if mime is None:
            raise ProviderError(self.name, "Unsupported image type for vision analysis.", retryable=False)
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        content = self.client.chat(
            self.name,
            self.model,
            [
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "分析这张商品图，只依据可见信息，按要求输出 JSON。"},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
                    ],
                },
            ],
            json_mode=True,
            max_tokens=1200,
            temperature=0.2,
        )
        payload = extract_json_object(content, self.name)
        raw_facts = payload.get("facts")
        if not isinstance(raw_facts, dict):
            raw_facts = {}
        facts: dict[str, str] = {}
        for key, value in raw_facts.items():
            if key not in ALLOWED_FACT_KEYS or value is None:
                continue
            if isinstance(value, list):
                text = "；".join(str(item) for item in value if str(item).strip())
            elif isinstance(value, dict):
                text = "；".join(f"{k}：{v}" for k, v in value.items())
            else:
                text = str(value)
            text = text.strip()
            if text:
                facts[key] = text[:900]
        if not facts:
            raise ProviderError(self.name, "Vision model returned no product facts.")
        notes_payload = payload.get("source_notes")
        if isinstance(notes_payload, list):
            notes = [str(note)[:300] for note in notes_payload if str(note).strip()]
        elif notes_payload:
            notes = [str(notes_payload)[:300]]
        else:
            notes = []
        notes = notes[:4] or [f"商品图已由 {self.name} 识别，仅包含可见特征。"]
        return {"facts": facts, "source_notes": notes, "mode": "live", "provider": self.name}

    def understand_document(self, document: str | bytes) -> dict:
        if isinstance(document, str):
            return {
                "facts": {"merchant_source_text": document.strip()[:8000]},
                "source_notes": ["商家提供的文字说明，其真实性需商家自行核对。"],
                "mode": "live",
            }
        raise ProviderNotConfigured(self.name, "PDF document extraction")

    def understand_audio(self, audio_path: str) -> dict:
        raise ProviderNotConfigured(self.name, "Audio understanding")
