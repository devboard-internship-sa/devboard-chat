from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config.logging import logger


class Settings(BaseSettings):
    INTERNAL_SERVICE_SECRET: SecretStr = Field(..., min_length=32)

    DEVBOARD_ISSUE_TRACKER_URL: str
    GEMINI_API_KEY: SecretStr

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


try:
    settings = Settings()
except Exception as e:
    logger.exception(e)
    raise SystemExit(1)
