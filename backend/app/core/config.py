from datetime import date
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    APP_NAME: str = "Lallooji & Sons — Vista Dome Tourism Experiences API"
    APP_ENV: str = "development"
    DEBUG: bool = False
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    DATABASE_URL: str
    REDIS_URL: str
    JWT_SECRET_KEY: str

    RAZORPAY_KEY_ID: str
    RAZORPAY_KEY_SECRET: str
    RAZORPAY_WEBHOOK_SECRET: str

    SMS_API_KEY: str

    AWS_REGION: str = "ap-south-1"
    S3_BUCKET: str

    BOOKING_END_DATE: date = date(2027, 2, 28)

    INITIAL_ADMIN_EMAIL: str = "admin@lallooji.com"
    INITIAL_ADMIN_PASSWORD: str = "ChangeMe@123"
    INITIAL_ADMIN_NAME: str = "Super Admin"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
