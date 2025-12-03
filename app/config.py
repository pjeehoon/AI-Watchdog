"""Application configuration."""

from pathlib import Path
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    app_name: str = "AI-Watchdog"
    debug: bool = False
    secret_key: str = "change-me-in-production"  # For JWT tokens

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/watchdog.db"

    # Encryption key for storing credentials
    encryption_key: str = "change-me-in-production"  # 32 bytes for Fernet

    # Scheduler
    check_interval_minutes: int = 5  # Default check interval

    # Naver
    naver_booking_base_url: str = "https://booking.naver.com"

    # Naver OAuth (get from https://developers.naver.com/apps)
    naver_client_id: str | None = None
    naver_client_secret: str | None = None
    naver_redirect_uri: str = "http://localhost:8000/api/auth/naver/callback"

    # Kakao OAuth (get from https://developers.kakao.com/console/app)
    kakao_client_id: str | None = None  # REST API Key
    kakao_client_secret: str | None = None  # Optional, for added security
    kakao_redirect_uri: str = "http://localhost:8000/api/auth/kakao/callback"

    # Firebase (for push notifications)
    firebase_credentials_path: str | None = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"

# Ensure data directory exists
DATA_DIR.mkdir(exist_ok=True)
