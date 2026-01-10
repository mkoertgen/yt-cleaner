"""Tests for YouTube class."""

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from yt.youtube import YouTube
from yt.models import Video


class TestYouTube:
    """Tests for YouTube class."""
    
    def test_init_uses_settings_defaults(self):
        """Test that defaults come from settings."""
        yt = YouTube()
        assert yt.credentials_file.name == "credentials.json"
        assert yt.token_file.name == "token.pickle"
    
    def test_init_custom_files(self, tmp_path):
        """Test custom credential file paths."""
        creds = tmp_path / "custom.json"
        token = tmp_path / "custom.pickle"
        yt = YouTube(credentials_file=creds, token_file=token)
        assert yt.credentials_file == creds
        assert yt.token_file == token
    
    def test_api_raises_without_auth(self):
        """Test accessing api before authenticate raises error."""
        yt = YouTube()
        with pytest.raises(RuntimeError, match="Not authenticated"):
            _ = yt.api
    
    def test_authenticate_no_credentials_file(self, tmp_path):
        """Test authenticate fails when credentials file missing."""
        yt = YouTube(
            credentials_file=tmp_path / "nonexistent.json",
            token_file=tmp_path / "token.pickle"
        )
        assert yt.authenticate() is False


class TestYouTubeWithMock:
    """Tests for YouTube class with mocked API."""
    
    @pytest.fixture
    def youtube_mock(self):
        """Create YouTube instance with mocked API."""
        yt = YouTube()
        yt._youtube = MagicMock()
        return yt
    
    def test_get_playlists(self, youtube_mock):
        """Test get_playlists returns Playlist objects."""
        youtube_mock.api.playlists().list().execute.return_value = {
            "items": [
                {"id": "PL123", "snippet": {"title": "Test Playlist", "description": "Desc"}}
            ]
        }
        youtube_mock.api.playlists().list_next.return_value = None
        
        playlists = youtube_mock.get_playlists()
        
        assert len(playlists) == 1
        assert playlists[0].id == "PL123"
        assert playlists[0].title == "Test Playlist"
    
    def test_get_videos(self, youtube_mock):
        """Test get_videos returns Video objects."""
        youtube_mock.api.playlistItems().list().execute.return_value = {
            "items": [
                {
                    "id": "item123",
                    "snippet": {
                        "resourceId": {"videoId": "vid456"},
                        "title": "Test Video",
                        "publishedAt": "2025-01-01T12:00:00Z"
                    }
                }
            ]
        }
        
        videos = youtube_mock.get_videos("PL123")
        
        assert len(videos) == 1
        assert videos[0].video_id == "vid456"
        assert videos[0].title == "Test Video"
    
    def test_delete_video_success(self, youtube_mock):
        """Test delete_video returns True on success."""
        youtube_mock.api.playlistItems().delete().execute.return_value = {}
        
        result = youtube_mock.delete_video("item123")
        
        assert result is True
    
    def test_delete_video_failure(self, youtube_mock):
        """Test delete_video returns False on failure."""
        youtube_mock.api.playlistItems().delete().execute.side_effect = Exception("API Error")
        
        result = youtube_mock.delete_video("item123")
        
        assert result is False


class TestWordMatch:
    """Tests for keyword matching logic."""
    
    def test_word_match_short_keyword_exact(self) -> None:
        """Test short keywords match as words, not substrings."""
        from yt.youtube import _word_match
        
        # "ai" should match as word
        assert _word_match("ai", "ai explained") is True
        assert _word_match("ai", "what is ai?") is True
        
        # "ai" should NOT match inside words
        assert _word_match("ai", "said") is False
        assert _word_match("ai", "contain") is False
    
    def test_word_match_black_vs_blackout(self) -> None:
        """Test 'black' doesn't match 'blackout'."""
        from yt.youtube import _word_match
        
        assert _word_match("black", "black lives matter") is True
        assert _word_match("black", "blackout in texas") is False
        assert _word_match("black", "the black swan") is True
    
    def test_word_match_long_keyword_substring(self) -> None:
        """Test longer keywords (>6 chars) allow substring match."""
        from yt.youtube import _word_match
        
        # Longer keywords use substring matching
        assert _word_match("python", "python tutorial") is True
        assert _word_match("pythonic", "pythonic code") is True
        assert _word_match("climate", "climate change") is True
        assert _word_match("psychology", "psychology today") is True
    
    def test_word_match_german_keywords(self) -> None:
        """Test German keywords work correctly."""
        from yt.youtube import _word_match
        
        assert _word_match("impfung", "impfung nebenwirkungen") is True
        assert _word_match("afd", "afd parteitag") is True
        assert _word_match("afd", "staffel") is False
    
    def test_word_match_special_chars(self) -> None:
        """Test keywords with special regex characters."""
        from yt.youtube import _word_match
        
        # Should not crash with regex special chars
        # Note: word boundaries don't work well with special chars
        # but the function should at least not crash
        assert _word_match("c++", "learn c++ today") is True
        assert _word_match("c#", "c# basics") is True
