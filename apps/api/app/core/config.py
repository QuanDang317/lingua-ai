import logging
from pathlib import Path
from typing import Literal
from pydantic import PrivateAttr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

def resolve_root_env_path(config_file: Path | str = __file__) -> Path:
    """Resolve `<repo_root>/.env` safely even inside shallow container layouts like `/app/app/core/config.py`."""
    parents = Path(config_file).resolve().parents
    for parent in parents[:5]:
        candidate = parent / ".env"
        if candidate.exists():
            return candidate
    return parents[min(4, len(parents) - 1)] / ".env"


ROOT_ENV_PATH = resolve_root_env_path()
DEFAULT_JWT_SECRET_KEY = "linguaai-super-secret-jwt-key-change-in-production-2026"
WEAK_JWT_SECRETS = {
    DEFAULT_JWT_SECRET_KEY,
    "secret",
    "changeme",
    "change-me",
    "dev-secret",
    "super-secret",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(ROOT_ENV_PATH), ".env"],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "LinguaAI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = ""

    DATABASE_URL: str = "postgresql+asyncpg://lingua:lingua_secret@localhost:5432/linguaai"
    LOCAL_SQLITE_URL: str = "sqlite+aiosqlite:///./linguaai_dev.db"
    AUTO_FALLBACK_SQLITE: bool = True

    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = DEFAULT_JWT_SECRET_KEY
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    LLM_PROVIDER: Literal["gemini", "openai", "adaptive_local"] = "gemini"
    VOICE_REALTIME_PROVIDER: Literal["gemini_live", "openai_realtime", "cascaded"] = "cascaded"
    PRONUNCIATION_PROVIDER: Literal["azure_speech", "text_heuristic_practice", "experimental_stub", "acoustic_dsp"] = "text_heuristic_practice"
    STT_PROVIDER: Literal["browser_web_speech", "whisper", "deepgram", "browser_hybrid"] = "browser_web_speech"
    TTS_PROVIDER: Literal["browser_web_speech", "edge_neural", "openai_tts", "elevenlabs"] = "browser_web_speech"
    ENABLE_UNOFFICIAL_TRANSLATE_FALLBACK: bool = False

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: float = 20.0
    GEMINI_MAX_RETRIES: int = 2
    GEMINI_DAILY_QUOTA_PER_USER: int = 100
    GEMINI_CACHE_TTL_SECONDS: int = 600
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = "eastasia"
    ELEVENLABS_API_KEY: str = ""
    DEEPGRAM_API_KEY: str = ""

    MAX_VOICE_SESSION_SECONDS: int = 900
    VOICE_CHUNK_MS: int = 100
    GATEKEEPER_PASS_THRESHOLD: float = 80.0

    _warned_deprecated_gemini_model: bool = PrivateAttr(default=False)

    @property
    def resolved_gemini_model(self) -> str:
        """Normalize empty or deprecated gemini-2.5-flash model names to gemini-3.5-flash-lite."""
        raw = self.GEMINI_MODEL.strip()
        if raw in {"", "gemini-2.5-flash"}:
            if not self._warned_deprecated_gemini_model:
                logger.warning(
                    "GEMINI_MODEL=%r is deprecated or empty; normalizing to 'gemini-3.5-flash-lite'.",
                    self.GEMINI_MODEL,
                )
                self._warned_deprecated_gemini_model = True
            return "gemini-3.5-flash-lite"
        return raw

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.APP_ENV.strip().lower() != "development":
            secret = self.JWT_SECRET_KEY.strip()
            if len(secret) < 32 or secret in WEAK_JWT_SECRETS or secret.lower() in WEAK_JWT_SECRETS:
                raise ValueError(
                    "JWT_SECRET_KEY must be a non-default secret with at least 32 characters when APP_ENV != 'development'."
                )
        return self


settings = Settings()


def get_allowed_origins() -> list[str]:
    """Return explicit CORS/WebSocket origins; localhost defaults apply in development only."""
    origins: list[str] = []
    if settings.FRONTEND_URL.strip():
        origins.append(settings.FRONTEND_URL.strip().rstrip("/"))
    if settings.CORS_ORIGINS.strip():
        for raw in settings.CORS_ORIGINS.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
    if settings.APP_ENV.strip().lower() == "development":
        for dev_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
            if dev_origin not in origins:
                origins.append(dev_origin)
    return origins
