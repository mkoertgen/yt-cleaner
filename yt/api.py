"""YouTube API client."""

import pickle
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Optional, Callable, TypeVar, ParamSpec

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build, Resource
from googleapiclient.errors import HttpError

from yt.config import settings
from yt.models import Video, Playlist


class QuotaExceededError(Exception):
    """Raised when YouTube API quota is exceeded."""
    pass


P = ParamSpec("P")
T = TypeVar("T")


def handle_quota(func: Callable[P, T]) -> Callable[P, T]:
    """Decorator to convert HttpError 403 quota errors to QuotaExceededError."""
    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return func(*args, **kwargs)
        except HttpError as e:
            if e.resp.status == 403 and "quotaExceeded" in str(e):
                raise QuotaExceededError("YouTube API quota exceeded. Resets at midnight PST.")
            raise
    return wrapper


class YouTube:
    """YouTube API client."""
    
    SCOPES = ["https://www.googleapis.com/auth/youtube"]
    
    def __init__(
        self,
        credentials_file: Optional[Path] = None,
        token_file: Optional[Path] = None
    ):
        self.credentials_file = credentials_file or settings.credentials_file
        self.token_file = token_file or settings.token_file
        self._youtube: Optional[Resource] = None
    
    def authenticate(self) -> bool:
        """Authenticate with YouTube API. Returns True if successful."""
        creds: Optional[Credentials] = None
        
        if self.token_file.exists():
            with open(self.token_file, "rb") as token:
                creds = pickle.load(token)
        
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not self.credentials_file.exists():
                    return False
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_file), self.SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            with open(self.token_file, "wb") as token:
                pickle.dump(creds, token)
        
        self._youtube = build("youtube", "v3", credentials=creds)
        return True
    
    @property
    def api(self) -> Resource:
        """Get authenticated YouTube API resource."""
        if self._youtube is None:
            raise RuntimeError("Not authenticated. Call authenticate() first.")
        return self._youtube
    
    @handle_quota
    def get_playlists(self) -> list[Playlist]:
        """Get all playlists for the authenticated user."""
        playlists: list[Playlist] = []
        request = self.api.playlists().list(part="snippet", mine=True, maxResults=50)
        
        while request:
            response = request.execute()
            for item in response.get("items", []):
                playlists.append(Playlist(
                    id=item["id"],
                    title=item["snippet"]["title"],
                    description=item["snippet"].get("description")
                ))
            request = self.api.playlists().list_next(request, response)
        
        return playlists
    
    @handle_quota
    def get_videos(self, playlist_id: str) -> list[Video]:
        """Get all videos from a playlist."""
        videos: list[Video] = []
        next_page_token: Optional[str] = None
        
        while True:
            request = self.api.playlistItems().list(
                playlistId=playlist_id,
                part="snippet,id",
                maxResults=50,
                pageToken=next_page_token
            )
            response = request.execute()
            
            for item in response.get("items", []):
                added_date = datetime.fromisoformat(
                    item["snippet"]["publishedAt"].replace("Z", "+00:00")
                ).replace(tzinfo=None)
                
                videos.append(Video(
                    playlist_item_id=item["id"],
                    video_id=item["snippet"]["resourceId"]["videoId"],
                    title=item["snippet"]["title"],
                    added_date=added_date
                ))
            
            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break
        
        return videos
    
    @handle_quota
    def enrich_videos(self, videos: list[Video]) -> list[Video]:
        """Fetch additional stats (views, likes) for videos."""
        if not videos:
            return videos
        
        enriched = []
        for i in range(0, len(videos), 50):
            batch = videos[i:i+50]
            video_ids = ",".join(v.video_id for v in batch)
            
            response = self.api.videos().list(
                part="statistics,snippet,contentDetails",
                id=video_ids
            ).execute()
            
            stats_map = {}
            for item in response.get("items", []):
                vid = item["id"]
                stats = item.get("statistics", {})
                snippet = item.get("snippet", {})
                details = item.get("contentDetails", {})
                stats_map[vid] = {
                    "view_count": int(stats.get("viewCount", 0)),
                    "like_count": int(stats.get("likeCount", 0)),
                    "channel_title": snippet.get("channelTitle"),
                    "duration": details.get("duration"),
                }
            
            for video in batch:
                if video.video_id in stats_map:
                    enriched.append(video.model_copy(update=stats_map[video.video_id]))
                else:
                    enriched.append(video)
        
        return enriched
    
    @handle_quota
    def delete_video(self, playlist_item_id: str) -> bool:
        """Delete a video from a playlist. Returns True if successful."""
        try:
            self.api.playlistItems().delete(id=playlist_item_id).execute()
            return True
        except HttpError:
            return False
    
    @handle_quota
    def add_video(self, playlist_id: str, video_id: str) -> bool:
        """Add a video to a playlist. Returns True if successful."""
        try:
            self.api.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": video_id
                        }
                    }
                }
            ).execute()
            return True
        except HttpError:
            return False
    
    @handle_quota
    def rename_playlist(self, playlist_id: str, new_title: str) -> bool:
        """Rename a playlist. Returns True if successful."""
        try:
            self.api.playlists().update(
                part="snippet",
                body={
                    "id": playlist_id,
                    "snippet": {
                        "title": new_title
                    }
                }
            ).execute()
            return True
        except HttpError:
            return False
    
    def get_playlist_id_by_name(self, name: str) -> Optional[str]:
        """Find playlist ID by name (case-insensitive)."""
        for pl in self.get_playlists():
            if pl.title.lower() == name.lower():
                return pl.id
        return None
