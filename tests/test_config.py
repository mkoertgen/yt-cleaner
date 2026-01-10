"""Tests for config."""

from pathlib import Path

import pytest

from yt.config import Settings


class TestSettings:
    """Tests for Settings class."""
    
    def test_default_values(self):
        """Test default settings values."""
        settings = Settings()
        
        assert settings.credentials_file == Path("credentials.json")
        assert settings.token_file == Path("token.pickle")
        assert settings.default_days == 14
        assert settings.default_playlist is None
        assert settings.headless is False
        assert settings.browser == "msedge"  # Real browser to avoid bot detection
    
    def test_env_prefix(self):
        """Test that settings use YT_ prefix."""
        assert Settings.model_config.get("env_prefix") == "YT_"
    
    def test_from_env(self, monkeypatch):
        """Test loading settings from environment variables."""
        monkeypatch.setenv("YT_DEFAULT_DAYS", "30")
        monkeypatch.setenv("YT_HEADLESS", "true")
        
        settings = Settings()
        
        assert settings.default_days == 30
        assert settings.headless is True
