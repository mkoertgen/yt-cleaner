"""Tests for models."""

from datetime import datetime, timedelta

import pytest

from yt.models import Video, Playlist


class TestVideo:
    """Tests for Video model."""
    
    def test_create_video(self) -> None:
        """Test creating a Video instance."""
        video = Video(
            playlist_item_id="abc123",
            video_id="xyz789",
            title="Test Video",
            added_date=datetime.now()
        )
        
        assert video.playlist_item_id == "abc123"
        assert video.video_id == "xyz789"
        assert video.title == "Test Video"
    
    def test_days_old_today(self) -> None:
        """Test days_old for video added today."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Today Video",
            added_date=datetime.now()
        )
        
        assert video.days_old == 0
    
    def test_days_old_week_ago(self) -> None:
        """Test days_old for video added a week ago."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Week Old Video",
            added_date=datetime.now() - timedelta(days=7)
        )
        
        assert video.days_old == 7
    
    def test_is_older_than_true(self) -> None:
        """Test is_older_than returns True for old videos."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Old Video",
            added_date=datetime.now() - timedelta(days=30)
        )
        
        assert video.is_older_than(14) is True
    
    def test_is_older_than_false(self) -> None:
        """Test is_older_than returns False for recent videos."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Recent Video",
            added_date=datetime.now() - timedelta(days=5)
        )
        
        assert video.is_older_than(14) is False


class TestPlaylist:
    """Tests for Playlist model."""
    
    def test_create_playlist(self) -> None:
        """Test creating a Playlist instance."""
        playlist = Playlist(
            id="PLxyz123",
            title="My Playlist",
            description="A test playlist"
        )
        
        assert playlist.id == "PLxyz123"
        assert playlist.title == "My Playlist"
        assert playlist.description == "A test playlist"
    
    def test_playlist_optional_fields(self) -> None:
        """Test Playlist with optional fields as None."""
        playlist = Playlist(id="PL123", title="Minimal")
        
        assert playlist.description is None
        assert playlist.video_count is None
