import logging

from app.core.config import settings
from app.prompts.product_page import PRODUCT_PAGE_SYSTEM_PROMPT
from app.providers.asr.mock import MockASRProvider
from app.providers.digital_human.mock import MockDigitalHumanProvider
from app.providers.digital_human.runninghub import RunningHubDigitalHumanProvider
from app.providers.llm.chat_completions import ChatCompletionsLLMProvider
from app.providers.llm.mock import MockLLMProvider
from app.providers.multimodal.dashscope import DashScopeVisionProvider
from app.providers.multimodal.mock import MockMultimodalProvider


logger = logging.getLogger(__name__)


def _secret(value) -> str:
    return value.get_secret_value() if hasattr(value, "get_secret_value") else str(value or "")


def _kind(value: str) -> str:
    return (value or "").strip().lower()


def build_llm_provider():
    kind = _kind(settings.llm_provider)
    if kind == "deepseek":
        api_key = _secret(settings.deepseek_api_key)
        model = settings.deepseek_model or "deepseek-chat"
        if api_key:
            provider = ChatCompletionsLLMProvider(
                name=f"deepseek:{model}",
                api_key=api_key,
                base_url=settings.deepseek_base_url,
                model=model,
                system_prompt=PRODUCT_PAGE_SYSTEM_PROMPT,
                timeout_seconds=settings.provider_timeout_seconds,
            )
            logger.info("LLM provider active: %s", provider.name)
            return provider
        logger.warning("LLM_PROVIDER=deepseek but DEEPSEEK_API_KEY is missing; using MockLLMProvider.")
    elif kind in {"dashscope", "qwen", "bailian"}:
        api_key = _secret(settings.dashscope_api_key)
        if api_key:
            provider = ChatCompletionsLLMProvider(
                name=f"dashscope:{settings.dashscope_llm_model}",
                api_key=api_key,
                base_url=settings.dashscope_base_url,
                model=settings.dashscope_llm_model,
                system_prompt=PRODUCT_PAGE_SYSTEM_PROMPT,
                timeout_seconds=settings.provider_timeout_seconds,
            )
            logger.info("LLM provider active: %s", provider.name)
            return provider
        logger.warning("LLM_PROVIDER=dashscope but DASHSCOPE_API_KEY is missing; using MockLLMProvider.")
    elif kind != "mock":
        logger.warning("LLM_PROVIDER=%s has no adapter in this build; using MockLLMProvider.", settings.llm_provider)
    return MockLLMProvider()


def build_multimodal_provider():
    kind = _kind(settings.multimodal_provider)
    if kind in {"dashscope", "qwen", "bailian"}:
        api_key = _secret(settings.dashscope_api_key)
        if api_key:
            provider = DashScopeVisionProvider(
                api_key=api_key,
                base_url=settings.dashscope_base_url,
                model=settings.dashscope_vl_model,
                timeout_seconds=settings.provider_timeout_seconds,
            )
            logger.info("Multimodal provider active: %s", provider.name)
            return provider
        logger.warning(
            "MULTIMODAL_PROVIDER=dashscope but DASHSCOPE_API_KEY is missing; using MockMultimodalProvider."
        )
    elif kind != "mock":
        logger.warning(
            "MULTIMODAL_PROVIDER=%s has no adapter in this build; using MockMultimodalProvider.",
            settings.multimodal_provider,
        )
    return MockMultimodalProvider()


llm_provider = build_llm_provider()
multimodal_provider = build_multimodal_provider()
asr_provider = MockASRProvider()


def build_digital_human_provider():
    kind = _kind(settings.digital_human_provider)
    if kind in {"runninghub", "running-hub", "heygem"}:
        api_key = _secret(settings.runninghub_api_key)
        workflow_id = (settings.runninghub_workflow_id or "").strip()
        if not api_key or not workflow_id:
            logger.warning(
                "DIGITAL_HUMAN_PROVIDER=runninghub but RUNNINGHUB_API_KEY / RUNNINGHUB_WORKFLOW_ID "
                "is missing; using MockDigitalHumanProvider."
            )
        else:
            provider = RunningHubDigitalHumanProvider(
                api_key=api_key,
                workflow_id=workflow_id,
                base_url=settings.runninghub_base_url,
                video_node=(settings.runninghub_video_node_id, settings.runninghub_video_field),
                audio_node=(settings.runninghub_audio_node_id, settings.runninghub_audio_field),
                output_node=(settings.runninghub_output_node_id, settings.runninghub_output_field),
                output_format=settings.runninghub_output_format,
                poll_seconds=settings.runninghub_poll_seconds,
                task_timeout_seconds=settings.runninghub_task_timeout_seconds,
            )
            logger.info(
                "Digital-human provider active: %s (workflow %s)",
                provider.name,
                provider.workflow_id,
            )
            return provider
    elif kind not in {"", "mock"}:
        logger.warning(
            "DIGITAL_HUMAN_PROVIDER=%s has no adapter in this build; using MockDigitalHumanProvider.",
            settings.digital_human_provider,
        )
    return MockDigitalHumanProvider()


digital_human_provider = build_digital_human_provider()


def provider_status() -> dict:
    """Public, non-sensitive description of the active adapters."""
    llm_live = not isinstance(llm_provider, MockLLMProvider)
    multimodal_live = not isinstance(multimodal_provider, MockMultimodalProvider)
    digital_live = not isinstance(digital_human_provider, MockDigitalHumanProvider)
    return {
        "llm": {"name": llm_provider.name, "live": llm_live},
        "multimodal": {"name": multimodal_provider.name, "live": multimodal_live},
        "digital_human": {
            "name": digital_human_provider.name,
            "live": digital_live,
            "supports_script": bool(getattr(digital_human_provider, "supports_script", True)),
            "supports_audio": bool(getattr(digital_human_provider, "supports_audio", True)),
        },
        "payment": {"name": "mock", "live": False},
    }
