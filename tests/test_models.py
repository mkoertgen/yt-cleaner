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
    
    def test_duration_seconds_parsing(self) -> None:
        """Test ISO 8601 duration parsing."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Test",
            added_date=datetime.now(),
            duration="PT1H2M30S"
        )
        assert video.duration_seconds == 3750  # 1*3600 + 2*60 + 30
        assert video.duration_minutes == 62.5
    
    def test_duration_seconds_minutes_only(self) -> None:
        """Test duration parsing with minutes only."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Test",
            added_date=datetime.now(),
            duration="PT15M"
        )
        assert video.duration_seconds == 900
        assert video.duration_minutes == 15.0
    
    def test_duration_seconds_no_duration(self) -> None:
        """Test duration returns 0 when not set."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Test",
            added_date=datetime.now()
        )
        assert video.duration_seconds == 0
        assert video.duration_minutes == 0.0
    
    def test_is_deleted_true(self) -> None:
        """Test is_deleted for unavailable videos."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Deleted video",
            added_date=datetime.now()
        )
        assert video.is_deleted is True
        
        video2 = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Private video",
            added_date=datetime.now()
        )
        assert video2.is_deleted is True
    
    def test_is_deleted_false(self) -> None:
        """Test is_deleted for normal videos."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Normal Video",
            added_date=datetime.now(),
            view_count=1000
        )
        assert video.is_deleted is False
    
    def test_score_deleted_video(self) -> None:
        """Test score is 0 for deleted videos."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Deleted video",
            added_date=datetime.now()
        )
        assert video.score == 0.0
    
    def test_score_popular_recent_video(self) -> None:
        """Test high score for popular recent video."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Viral Video",
            added_date=datetime.now(),
            view_count=1_000_000,
            like_count=50_000,
            duration="PT60M"
        )
        # Should be high (0.6+)
        assert video.score >= 0.6
        assert video.score <= 1.0
    
    def test_score_old_low_views(self) -> None:
        """Test lower score for old video with few views."""
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Old Video",
            added_date=datetime.now() - timedelta(days=730),
            view_count=1000,
            like_count=10,
            duration="PT5M"
        )
        # Should be low-medium
        assert video.score >= 0.1
        assert video.score <= 0.4
    
    def test_score_normalized_range(self) -> None:
        """Test score is always in 0-1 range."""
        # Edge case: extremely viral
        video = Video(
            playlist_item_id="abc",
            video_id="xyz",
            title="Super Viral",
            added_date=datetime.now(),
            view_count=100_000_000,
            like_count=10_000_000,
            duration="PT2H"
        )
        assert 0.0 <= video.score <= 1.0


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
