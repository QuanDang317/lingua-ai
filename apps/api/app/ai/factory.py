from typing import Any

from app.ai.interfaces.llm import LLMProvider, PronunciationProvider
from app.ai.providers.llm_providers import ExperimentalPronunciationStub, HybridLLMAdapter
from app.core.config import settings


class AIProviderFactory:
    """Central factory resolving configured AI adapters from environment settings."""

    _llm_instance: LLMProvider | None = None
    _pronunciation_instance: PronunciationProvider | None = None

    @classmethod
    def get_llm_provider(cls) -> LLMProvider:
        if cls._llm_instance is None:
            cls._llm_instance = HybridLLMAdapter(settings.LLM_PROVIDER)
        return cls._llm_instance

    @classmethod
    def get_pronunciation_provider(cls) -> PronunciationProvider:
        if cls._pronunciation_instance is None:
            cls._pronunciation_instance = ExperimentalPronunciationStub()
        return cls._pronunciation_instance

    @classmethod
    def status_summary(cls) -> dict[str, Any]:
        return {
            "llm_provider": cls.get_llm_provider().provider_name,
            "voice_realtime_provider": "cascaded_browser_stt_gemini_llm_browser_tts",
            "pronunciation_provider": cls.get_pronunciation_provider().provider_name,
            "stt_provider": "browser_web_speech_api (client_side)",
            "tts_provider": "browser_web_speech_api (client_side)",
            "gemini_live_available": False,
            "voice_pipeline": "browser_stt_gemini_llm_browser_tts",
            "offline_capable": False,
            "pronunciation_scoring": "UNSUPPORTED",
            "gemini_model": settings.resolved_gemini_model,
        }
