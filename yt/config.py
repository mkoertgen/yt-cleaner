"""Configuration with pydantic-settings."""

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with .env support."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="YT_",
        extra="ignore"
    )
    
    # OAuth2 credentials
    credentials_file: Path = Path("credentials.json")
    token_file: Path = Path("token.pickle")
    
    # Default cleanup settings
    default_days: int = 14
    default_playlist: Optional[str] = None


# Global settings instance
settings = Settings()
