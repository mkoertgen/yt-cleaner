"""YouTube API - Klasse + Click-Commands."""

import pickle
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build, Resource

from yt.config import settings
from yt.models import Video, Playlist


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
    
    def delete_video(self, playlist_item_id: str) -> bool:
        """Delete a video from a playlist. Returns True if successful."""
        try:
            self.api.playlistItems().delete(id=playlist_item_id).execute()
            return True
        except Exception:
            return False
    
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
        except Exception:
            return False
    
    def get_playlist_id_by_name(self, name: str) -> Optional[str]:
        """Find playlist ID by name (case-insensitive)."""
        for pl in self.get_playlists():
            if pl.title.lower() == name.lower():
                return pl.id
        return None


# --- Click Commands ---

@click.command()
def playlists():
    """Show all your playlists."""
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌ Authentication failed. Check credentials.json")
        return
    
    click.echo("📋 Your Playlists:\n")
    for pl in yt.get_playlists():
        click.echo(f"  📺 {pl.title}")
        click.echo(f"     ID: {pl.id}")
        if pl.description:
            click.echo(f"     {pl.description[:60]}")
        click.echo()


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist ID")
def stats(playlist: str):
    """Show statistics for a playlist."""
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    videos = yt.get_videos(playlist)
    
    if not videos:
        click.echo("✅ Playlist is empty!")
        return
    
    click.echo(f"📺 Total videos: {len(videos)}\n")
    
    # Age distribution
    last_7 = len([v for v in videos if v.days_old <= 7])
    last_14 = len([v for v in videos if v.days_old <= 14])
    last_30 = len([v for v in videos if v.days_old <= 30])
    older = len([v for v in videos if v.days_old > 90])
    
    click.echo("📊 Age distribution:")
    click.echo(f"   • Last 7 days: {last_7}")
    click.echo(f"   • Last 14 days: {last_14}")
    click.echo(f"   • Last 30 days: {last_30}")
    if older > 0:
        click.echo(f"   • Older than 90 days: {older}")
    
    # Oldest videos
    sorted_videos = sorted(videos, key=lambda v: v.added_date)
    click.echo(f"\n🕐 Oldest videos:")
    for v in sorted_videos[:5]:
        click.echo(f"   • {v.title[:50]} ({v.days_old} days)")


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist ID")
@click.option("--days", "-d", default=settings.default_days, help="Remove videos older than N days")
@click.option("--dry-run", is_flag=True, help="Preview without deleting")
@click.option("--auto", is_flag=True, help="Delete without confirmation")
def cleanup(playlist: str, days: int, dry_run: bool, auto: bool):
    """Remove old videos from a playlist."""
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    videos = yt.get_videos(playlist)
    old_videos = [v for v in videos if v.is_older_than(days)]
    
    if not old_videos:
        click.echo(f"✅ No videos older than {days} days!")
        return
    
    click.echo(f"🗑️  Found {len(old_videos)} videos older than {days} days:\n")
    for v in old_videos[:10]:
        click.echo(f"   • {v.title[:50]} ({v.days_old} days)")
    if len(old_videos) > 10:
        click.echo(f"   ... and {len(old_videos) - 10} more")
    
    if dry_run:
        click.echo("\n🔍 DRY RUN - No videos deleted")
        return
    
    if not auto and not click.confirm(f"\nDelete {len(old_videos)} videos?"):
        click.echo("❌ Cancelled")
        return
    
    deleted = sum(1 for v in old_videos if yt.delete_video(v.playlist_item_id))
    click.echo(f"\n✅ Deleted {deleted}/{len(old_videos)} videos")


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist name or ID")
@click.option("--file", "-f", "file_path", type=click.Path(exists=True), help="JSON file with video IDs")
@click.option("--ids", "-i", help="Comma-separated video IDs (alternative to --file)")
@click.option("--dry-run", is_flag=True, help="Preview without adding")
def add(playlist: str, file_path: str | None, ids: str | None, dry_run: bool):
    """Add videos to a playlist by video ID."""
    import json
    
    if not file_path and not ids:
        click.echo("❌ Provide either --file or --ids!")
        return
    
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    # Resolve playlist name to ID if needed
    playlist_id = playlist
    if not playlist.startswith("PL"):
        resolved = yt.get_playlist_id_by_name(playlist)
        if resolved:
            playlist_id = resolved
            click.echo(f"📺 Playlist: {playlist} ({playlist_id})")
        else:
            click.echo(f"❌ Playlist '{playlist}' not found!")
            return
    
    # Parse video IDs
    if file_path:
        content = Path(file_path).read_text().strip()
        video_ids = json.loads(content)
    else:
        video_ids = [vid.strip() for vid in ids.split(",") if vid.strip()]
    
    if not video_ids:
        click.echo("❌ No video IDs provided!")
        return
    
    click.echo(f"📦 Adding {len(video_ids)} videos to playlist...\n")
    
    if dry_run:
        for vid in video_ids[:10]:
            click.echo(f"   📺 {vid}")
        if len(video_ids) > 10:
            click.echo(f"   ... and {len(video_ids) - 10} more")
        click.echo("\n🔍 DRY RUN - No videos added")
        return
    
    added = 0
    errors = 0
    for vid in video_ids:
        if yt.add_video(playlist_id, vid):
            added += 1
            click.echo(f"   ✅ {vid}")
        else:
            errors += 1
            click.echo(f"   ❌ {vid} (failed)")
    
    click.echo(f"\n✅ Added {added}/{len(video_ids)} videos")
    if errors > 0:
        click.echo(f"   ⚠️  {errors} failed (may already exist or be unavailable)")
