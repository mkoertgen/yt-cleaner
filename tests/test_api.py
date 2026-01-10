"""Tests for YouTube API client."""

from unittest.mock import MagicMock

import pytest

from yt.api import YouTube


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
        """Test delete_video returns False on HttpError."""
        from googleapiclient.errors import HttpError
        
        resp = MagicMock()
        resp.status = 404
        youtube_mock.api.playlistItems().delete().execute.side_effect = HttpError(resp, b"Not found")
        
        result = youtube_mock.delete_video("item123")
        
        assert result is False
