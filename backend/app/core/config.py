import json
from functools import lru_cache
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_origins(v: Any) -> list[str]:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, str) and v.startswith("["):
        try:
            parsed = json.loads(v)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except Exception:
            pass
    elif isinstance(v, list):
        return [str(item) for item in v]
    return ["http://localhost:3000", "http://localhost:5173"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application settings
    PROJECT_NAME: str = "Get Idiomas AI Writing System"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # PostgreSQL Database settings
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "get_idiomas"
    DATABASE_URL: str | None = None
    DB_ECHO: bool = False

    # Redis Cache & Broker settings
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str | None = None
    CELERY_RESULT_BACKEND: str | None = None
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Internal AI Service settings (decoupled HTTP communication)
    AI_SERVICE_URL: str = "http://localhost:8001"
    AI_SERVICE_INTERNAL_API_KEY: str = ""
    AI_SERVICE_TIMEOUT_SECONDS: float = 30.0

    # Homework Weekly Access Token & Gamification settings
    HOMEWORK_TOKEN_TTL_DAYS: int = 10
    HOMEWORK_SCHOOL_WEEKDAYS: list[int] = Field(
        default=[0, 1, 2, 3, 4],
        description="ISO weekdays (0=Mon..6=Sun) counted for homework streaks",
    )
    FRONTEND_PUBLIC_BASE_URL: str = "http://localhost:5173"

    # Optional SMTP settings for family weekly summary delivery (HW-BE-06)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "no-reply@getidiomas.local"
    SMTP_USE_TLS: bool = True

    # CORS settings
    ALLOWED_ORIGINS: Annotated[list[str], BeforeValidator(_parse_origins)] = Field(
        default=["http://localhost:3000", "http://localhost:5173"]
    )

    # JWT Authentication settings
    JWT_SECRET_KEY: str = "dev-insecure-jwt-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    SUPERADMIN_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Optional external observability tool URLs shown in SuperAdmin Backoffice
    DOZZLE_PUBLIC_URL: str = ""
    FLOWER_PUBLIC_URL: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def celery_broker_url(self) -> str:
        return self.CELERY_BROKER_URL or self.REDIS_URL

    @computed_field  # type: ignore[prop-decorator]
    @property
    def celery_result_backend(self) -> str:
        return self.CELERY_RESULT_BACKEND or self.REDIS_URL

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        if self.DATABASE_URL:
            # Ensure asyncpg dialect is specified if standard postgresql:// is provided
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace(
                    "postgresql://", "postgresql+asyncpg://", 1
                )
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
