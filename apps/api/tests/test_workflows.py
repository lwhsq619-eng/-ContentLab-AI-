import json

import pytest

from app.providers.asr.mock import MockASRProvider
from app.providers.errors import ProviderError, ProviderNotConfigured
from app.providers.digital_human.mode_b import ComposedDigitalHumanProvider
from app.providers.llm.chat_completions import ChatCompletionsLLMProvider
from app.providers.llm.mock import MockLLMProvider
from app.providers.multimodal.dashscope import DashScopeVisionProvider
from app.providers.multimodal.mock import MockMultimodalProvider
from app.providers.timeout import call_provider
from app.schemas.business import ProductPageSchema
from app.services.product_analysis import ProductAnalysisService
from app.services.product_page_renderer import ProductPageRenderer


def product_input() -> dict:
    return {
        "name": "Field Bottle",
        "price": "25.00",
        "selling_points": ["Reusable"],
        "specifications": "500 ml",
        "theme": "sage",
    }


def test_audio_falls_back_to_separate_asr_when_multimodal_provider_lacks_audio() -> None:
    analysis = ProductAnalysisService(
        MockMultimodalProvider(),
        MockLLMProvider(),
        MockASRProvider(),
    )

    with pytest.raises(ProviderNotConfigured, match="Speech recognition"):
        analysis.analyze(product_input(), [{"path": "voice.wav"}])


def test_text_document_claims_are_preserved_as_unverified_source_facts(tmp_path) -> None:
    document = tmp_path / "brief.txt"
    document.write_text("Merchant says: made from recycled steel.", encoding="utf-8")
    analysis = ProductAnalysisService(
        MockMultimodalProvider(),
        MockLLMProvider(),
        MockASRProvider(),
    )

    output = analysis.analyze(product_input(), [{"path": str(document)}])

    assert output.product_facts["name"] == "Field Bottle"
    assert output.product_facts["document_text"] == "Merchant says: made from recycled steel."
    assert any("not independently verified" in note for note in output.source_notes)
    assert output.mode == "demo"


def test_structured_page_renderer_escapes_untrusted_model_text() -> None:
    output = ProductPageSchema.model_validate(
        {
            "mode": "demo",
            "provider": "test-provider",
            "title": "<script>alert(1)</script>",
            "description": "Description",
            "price": "25.00",
            "product_facts": {"name": "Item"},
            "positioning": "Unverified hypothesis",
            "target_audience": "Needs merchant confirmation",
            "selling_points": [],
            "inferences": [],
            "source_notes": [],
            "sections": [
                {"type": "hero", "title": "<img src=x>", "body": "safe text"}
            ],
            "notice": "demo",
        }
    )

    html = ProductPageRenderer().render_html(output, "sage")

    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html


def test_provider_calls_apply_declared_timeout() -> None:
    class SlowProvider:
        name = "slow-test"
        timeout_seconds = 0.01

        def call(self) -> str:
            import time
            time.sleep(0.1)
            return "late"

    provider = SlowProvider()

    with pytest.raises(ProviderError, match="timed out"):
        call_provider(provider, provider.call)


def test_composed_digital_human_mode_uses_independent_tts_and_lip_sync() -> None:
    class TestTTS:
        name = "test-tts"
        timeout_seconds = 1

        def synthesize(self, text: str, voice_id: str) -> bytes:
            assert text == "Hello"
            assert voice_id == "avatar-1"
            return b"audio"

    class TestLipSync:
        name = "test-lip-sync"
        timeout_seconds = 1

        def synchronize(self, audio: bytes, avatar_id: str, aspect_ratio: str) -> bytes:
            assert audio == b"audio"
            assert avatar_id == "avatar-1"
            assert aspect_ratio == "16:9"
            return b"\x00\x00\x00\x18ftypisommock"

    provider = ComposedDigitalHumanProvider(TestTTS(), TestLipSync())

    result = provider.generate_video("Hello", "avatar-1", "16:9", "request-1")

    assert result.mode == "composed"
    assert result.demo is False
    assert result.content_type == "video/mp4"


def test_multimodal_audio_capability_skips_separate_asr() -> None:
    class AudioCapableMock(MockMultimodalProvider):
        supports_audio = True

        def understand_audio(self, _audio_path: str) -> dict:
            return {"facts": {"audio_notes": "Merchant voice notes."}, "source_notes": ["mock-audio"]}

    analysis = ProductAnalysisService(AudioCapableMock(), MockLLMProvider(), MockASRProvider())
    output = analysis.analyze(product_input(), [{"path": "voice.wav"}])

    assert output.product_facts["audio_notes"] == "Merchant voice notes."
    assert "mock-audio" in output.source_notes


def test_live_llm_provider_marks_output_as_live_and_normalizes() -> None:
    class FakeClient:
        def chat(self, _provider, _model, _messages, **kwargs):
            assert kwargs["json_mode"] is True
            return json.dumps(
                {
                    "title": "测试商品",
                    "description": "描述",
                    "price": "¥99",
                    "product_facts": {"name": "测试商品", "price": "¥99"},
                    "positioning": "建议定位",
                    "target_audience": "建议人群",
                    "selling_points": ["卖点一"],
                    "sections": [{"type": "story", "title": "故事", "body": "正文"}],
                    "notice": "AI 生成，请核对",
                },
                ensure_ascii=False,
            )

    provider = ChatCompletionsLLMProvider(
        name="deepseek:deepseek-chat",
        api_key="test-key",
        base_url="https://example.test",
        model="deepseek-chat",
        system_prompt="system",
        client=FakeClient(),
    )
    result = provider.analyze_and_write_product_page({"name": "测试商品"}, [])

    assert result["mode"] == "live"
    assert result["provider"] == "deepseek:deepseek-chat"
    assert result["specs"] == [] and result["faq"] == []


def test_vision_provider_joins_list_values_and_marks_live(tmp_path) -> None:
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 24)

    class FakeClient:
        def chat(self, _provider, _model, _messages, **kwargs):
            assert kwargs["json_mode"] is True
            return json.dumps(
                {
                    "facts": {"product_name": "电动剃须刀", "visible_features": ["三刀头", "蓝色机身"]},
                    "source_notes": ["图中可见 KONKA 标识。"],
                },
                ensure_ascii=False,
            )

    provider = DashScopeVisionProvider(
        api_key="test-key",
        base_url="https://example.test",
        model="qwen3-vl-plus",
        client=FakeClient(),
    )
    result = provider.understand_image(str(image))

    assert result["facts"]["visible_features"] == "三刀头；蓝色机身"
    assert result["mode"] == "live"
    assert "KONKA" in result["source_notes"][0]


def test_renderer_outputs_gallery_specs_and_faq(tmp_path) -> None:
    import base64

    image = tmp_path / "one.png"
    image.write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        )
    )
    output = ProductPageSchema.model_validate(
        {
            "mode": "live",
            "provider": "test",
            "title": "测试商品",
            "subtitle": "副标题",
            "badge": "主推",
            "description": "描述",
            "price": "¥99",
            "product_facts": {"brand": "KONKA"},
            "positioning": "建议定位",
            "target_audience": "建议人群",
            "selling_points": ["卖点一", "卖点二"],
            "highlights": [{"title": "亮点", "body": "说明"}],
            "specs": [{"label": "颜色", "value": "蓝色"}],
            "faq": [{"question": "怎么清洁？", "answer": "按说明书清洁。"}],
            "inferences": ["人群为推测"],
            "source_notes": ["商家自述"],
            "sections": [{"type": "story", "title": "品牌", "body": "正文"}],
            "notice": "AI 生成内容",
        }
    )

    html = ProductPageRenderer().render_html(output, "sage", images=[str(image)])

    assert "data:image/" in html
    assert "规格参数" in html and "常见问题" in html
    assert "为什么选择它" in html
    assert "<script>" not in html

