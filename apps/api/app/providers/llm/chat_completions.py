import logging

from app.providers.errors import ProviderError
from app.providers.openai_compat import ChatCompletionsClient, extract_json_object

logger = logging.getLogger(__name__)


class ChatCompletionsLLMProvider:
    """Product-page copywriter backed by any OpenAI-compatible chat API.

    The provider returns structured data only. It never returns markup and it
    labels its own output as live-model generation so the UI can distinguish it
    from the deterministic demo template.
    """

    def __init__(
        self,
        name: str,
        api_key: str,
        base_url: str,
        model: str,
        system_prompt: str,
        timeout_seconds: int = 120,
        client: ChatCompletionsClient | None = None,
    ) -> None:
        self.name = name
        self.model = model
        self.system_prompt = system_prompt
        self.timeout_seconds = timeout_seconds
        self.client = client or ChatCompletionsClient(
            api_key=api_key, base_url=base_url, timeout_seconds=timeout_seconds
        )

    def analyze_and_write_product_page(self, verified_facts: dict, source_notes: list[str]) -> dict:
        import json

        user_payload = json.dumps(
            {"merchant_facts": verified_facts, "source_notes": source_notes},
            ensure_ascii=False,
        )
        content = self.client.chat(
            self.name,
            self.model,
            [
                {"role": "system", "content": self.system_prompt},
                {
                    "role": "user",
                    "content": (
                        "以下是商家提供的事实与图片来源说明，请输出商品详情页 JSON：\n"
                        + user_payload
                    ),
                },
            ],
            json_mode=True,
            max_tokens=6000,
            temperature=0.5,
        )
        payload = extract_json_object(content, self.name)
        payload["mode"] = "live"
        payload["provider"] = self.name
        self._normalize(payload)
        return payload

    @staticmethod
    def _normalize(payload: dict) -> None:
        """Coerce model output into the shapes ProductPageSchema requires."""
        for key in ("title", "subtitle", "badge", "description", "price", "positioning", "target_audience", "notice"):
            value = payload.get(key, "")
            payload[key] = "" if value is None else str(value)

        facts = payload.get("product_facts")
        if not isinstance(facts, dict):
            facts = {}
        payload["product_facts"] = {
            str(key): value if isinstance(value, str) else "；".join(value) if isinstance(value, list) else str(value)
            for key, value in facts.items()
            if value is not None
        }

        for key in ("selling_points", "inferences", "source_notes"):
            value = payload.get(key)
            if not isinstance(value, list):
                value = [str(value)] if value else []
            payload[key] = [str(item) for item in value if str(item).strip()]

        for key in ("highlights", "specs", "faq", "sections"):
            value = payload.get(key)
            payload[key] = value if isinstance(value, list) else []

        if not payload["sections"]:
            raise ProviderError(
                payload["provider"], "Model returned no product page sections.", retryable=False
            )
