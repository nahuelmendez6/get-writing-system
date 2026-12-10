from functools import lru_cache
from typing import Any, Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("ai_service/.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "Get Idiomas AI Evaluation Service"
    VERSION: str = "0.1.0"
    LOG_LEVEL: str = "INFO"
    HOST: str = "0.0.0.0"
    PORT: int = 8001

    # Internal API security
    INTERNAL_API_KEY: str | None = None

    # LLM Settings
    LLM_PROVIDER: Literal["mock", "openai", "anthropic", "gemini"] = "mock"
    LLM_MODEL_NAME: str = "gemini-3.5-flash"
    INGEST_LLM_MODEL_NAME: str = "gemini-3-flash-preview"
    LLM_TEMPERATURE: float = 0.2
    LLM_TIMEOUT_SECONDS: int = 45

    # API Keys & Custom Providers (e.g. Ollama via OPENAI_API_BASE)
    OPENAI_API_KEY: str | None = None
    OPENAI_API_BASE: str | None = None
    GEMINI_API_KEY: str | None = None
    GEMINI_APY_KEY: str | None = None  # Tolerates common typo
    ANTHROPIC_API_KEY: str | None = None

    @model_validator(mode="before")
    @classmethod
    def check_gemini_key_alias(cls, data: Any) -> Any:
        if isinstance(data, dict) and not data.get("GEMINI_API_KEY") and data.get("GEMINI_APY_KEY"):
            data["GEMINI_API_KEY"] = data["GEMINI_APY_KEY"]
        return data

    # Privacy & Zero Data Retention
    ENFORCE_ZDR: bool = True
    SANITIZE_PII: bool = True

    # AI Text Detection Settings
    AI_DETECTION_THRESHOLD: float = 0.70


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
