from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./data/verifyflow.db"
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_ALG: str = "HS256"
    JWT_EXPIRES_HOURS: int = 24 * 7

    APP_BASE_URL: str = "http://localhost:8080"
    FRONTEND_URL: str = "http://localhost:5173"
    UPLOAD_DIR: str = "./data/uploads"

    CLAMAV_ENABLED: bool = False
    CLAMAV_HOST: str = "127.0.0.1"
    CLAMAV_PORT: int = 3310
    CLAMAV_TIMEOUT_SECONDS: float = 10.0

    SENTRY_DSN: str = ""
    SENTRY_ENVIRONMENT: str = "development"
    SENTRY_RELEASE: str = ""
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.0, ge=0, le=1)

    OTEL_SERVICE_NAME: str = "verifyflow-api"
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""
    OTEL_TRACES_SAMPLE_RATE: float = Field(default=1.0, ge=0, le=1)

    OPENAI_API_KEY: str = ""
    AI_PROVIDER: str = "openai"     # openai | mock
    OCR_PROVIDER: str = "openai"    # openai | mock
    FACE_MATCH_PROVIDER: str = "openai"
    LIVENESS_PROVIDER: str = "openai"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "no-reply@verifyflow.local"


settings = Settings()
