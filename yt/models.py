"""Video and Playlist models."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, computed_field


class Video(BaseModel):
    """Represents a video in a playlist."""
    
    playlist_item_id: str
    video_id: str
    title: str
    added_date: datetime
    
    @computed_field  # type: ignore[prop-decorator]
    @property
    def days_old(self) -> int:
        """Return how many days ago this video was added."""
        return (datetime.now() - self.added_date).days
    
    def is_older_than(self, days: int) -> bool:
        """Check if video was added more than N days ago."""
        return self.days_old > days


class Playlist(BaseModel):
    """Represents a YouTube playlist."""
    
    id: str
    title: str
    description: Optional[str] = None
    video_count: Optional[int] = None
