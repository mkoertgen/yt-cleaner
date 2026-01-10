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
from googleapiclient.errors import HttpError

from yt.config import settings


class QuotaExceededError(Exception):
    """Raised when YouTube API quota is exceeded."""
    pass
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
        except HttpError as e:
            if e.resp.status == 403 and "quotaExceeded" in str(e):
                raise QuotaExceededError("YouTube API quota exceeded. Resets at midnight PST.")
            return False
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
    
    def enrich_videos(self, videos: list[Video]) -> list[Video]:
        """Fetch additional stats (views, likes) for videos."""
        if not videos:
            return videos
        
        # YouTube API allows max 50 video IDs per request
        enriched = []
        for i in range(0, len(videos), 50):
            batch = videos[i:i+50]
            video_ids = ",".join(v.video_id for v in batch)
            
            try:
                response = self.api.videos().list(
                    part="statistics,snippet,contentDetails",
                    id=video_ids
                ).execute()
            except HttpError as e:
                if e.resp.status == 403 and "quotaExceeded" in str(e):
                    raise QuotaExceededError("YouTube API quota exceeded. Resets at midnight PST.")
                raise
            
            # Create lookup by video_id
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
            
            # Enrich each video
            for video in batch:
                if video.video_id in stats_map:
                    s = stats_map[video.video_id]
                    enriched.append(video.model_copy(update=s))
                else:
                    enriched.append(video)
        
        return enriched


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


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist name or ID")
@click.option("--top", "-n", default=20, help="Show top N videos by score")
@click.option("--keywords", "-k", is_flag=True, help="Show keyword analysis")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def analyze(playlist: str, top: int, keywords: bool, as_json: bool):
    """Analyze videos in a playlist (views, likes, score)."""
    import json as json_lib
    from collections import Counter
    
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
            click.echo(f"📺  Playlist: {playlist}")
        else:
            click.echo(f"❌  Playlist '{playlist}' not found!")
            return
    
    click.echo("📊  Fetching video data...")
    videos = yt.get_videos(playlist_id)
    
    if not videos:
        click.echo("✅ Playlist is empty!")
        return
    
    click.echo(f"   Found {len(videos)} videos, enriching with stats...")
    videos = yt.enrich_videos(videos)
    
    # Sort by score
    videos_sorted = sorted(videos, key=lambda v: v.score, reverse=True)
    
    if as_json:
        data = [
            {
                "video_id": v.video_id,
                "title": v.title,
                "score": v.score,
                "views": v.view_count,
                "likes": v.like_count,
                "days_old": v.days_old,
                "channel": v.channel_title,
                "keywords": v.extract_keywords(),
            }
            for v in videos_sorted
        ]
        click.echo(json_lib.dumps(data, indent=2))
        return
    
    # Summary stats
    scores = [v.score for v in videos]
    avg_score = sum(scores) / len(scores) if scores else 0
    deleted_count = len([v for v in videos if v.is_deleted])
    
    click.echo(f"\n📈  Score Distribution (0.0 - 1.0):")
    click.echo(f"   Average: {avg_score:.3f}")
    click.echo(f"   Best:    {max(scores):.3f}")
    click.echo(f"   Worst:   {min(scores):.3f}")
    
    # Score buckets (normalized 0-1)
    excellent = len([s for s in scores if s >= 0.7])
    good = len([s for s in scores if 0.5 <= s < 0.7])
    okay = len([s for s in scores if 0.3 <= s < 0.5])
    poor = len([s for s in scores if 0 < s < 0.3])
    
    click.echo(f"\n   🌟  Excellent (0.7+):  {excellent}")
    click.echo(f"   ✅  Good (0.5-0.7):    {good}")
    click.echo(f"   😐  Okay (0.3-0.5):    {okay}")
    click.echo(f"   ⚠️   Poor (<0.3):      {poor}")
    if deleted_count:
        click.echo(f"   🗑️   Deleted/Private:  {deleted_count}")
    
    # Top videos
    click.echo(f"\n🏆  Top {top} Videos:")
    for i, v in enumerate(videos_sorted[:top], 1):
        views_str = f"{v.view_count:,}" if v.view_count else "?"
        dur_str = f"{v.duration_minutes:.0f}min" if v.duration_seconds else "?"
        click.echo(f"   {i:2}. [{v.score:.3f}] {v.title[:40]}...")
        click.echo(f"       👁️  {views_str} | ⏱️  {dur_str} | 📅  {v.days_old}d | 📺  {v.channel_title or '?'}")
    
    # Keyword analysis
    if keywords:
        click.echo(f"\n🏷️   Keyword Analysis:")
        all_keywords: list[str] = []
        for v in videos:
            all_keywords.extend(v.extract_keywords())
        
        if all_keywords:
            counter = Counter(all_keywords)
            for kw, count in counter.most_common(15):
                click.echo(f"   {kw}: {count}")
        else:
            click.echo("   No keywords found")
    
    # Low-score candidates for deletion
    poor_videos = [v for v in videos_sorted if 0 < v.score < 0.3]
    deleted_videos = [v for v in videos if v.is_deleted]
    
    if deleted_videos:
        click.echo(f"\n🗑️   Deleted/Private videos ({len(deleted_videos)}):")
        for v in deleted_videos[:5]:
            click.echo(f"   • {v.title} (id: {v.video_id})")
        if len(deleted_videos) > 5:
            click.echo(f"   ... and {len(deleted_videos) - 5} more")
        click.echo(f"\n   💡  Run: yt prune -p \"{playlist}\" --deleted")
    
    if poor_videos:
        click.echo(f"\n⚠️   Low-score candidates ({len(poor_videos)} videos):")
        for v in poor_videos[:5]:
            click.echo(f"   [{v.score:.3f}] {v.title[:50]}...")


@click.command()
@click.option("--playlist", "-p", default=None, help="Playlist name or ID (or use --all)")
@click.option("--all", "all_playlists", is_flag=True, help="Process all playlists")
@click.option("--threshold", "-t", default=0.3, type=float, help="Delete videos with score below this (0.0-1.0)")
@click.option("--deleted", "deleted_only", is_flag=True, help="Only delete unavailable videos (deleted/private)")
@click.option("--dry-run", is_flag=True, help="Preview without deleting")
@click.option("--auto", is_flag=True, help="Delete without confirmation")
def prune(playlist: str | None, all_playlists: bool, threshold: float, deleted_only: bool, dry_run: bool, auto: bool):
    """Delete low-score or unavailable videos from a playlist."""
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌  Authentication failed.")
        return
    
    if not playlist and not all_playlists:
        click.echo("❌  Provide --playlist or --all")
        return
    
    # Get list of playlists to process
    if all_playlists:
        all_pls = yt.get_playlists()
        playlist_ids = [(p.id, p.title) for p in all_pls]
        click.echo(f"📋  Processing {len(playlist_ids)} playlists...")
    else:
        playlist_id = playlist
        if not playlist.startswith("PL"):
            resolved = yt.get_playlist_id_by_name(playlist)
            if resolved:
                playlist_id = resolved
            else:
                click.echo(f"❌  Playlist '{playlist}' not found!")
                return
        playlist_ids = [(playlist_id, playlist)]
    
    total_deleted = 0
    total_found = 0
    
    try:
        for pl_id, pl_name in playlist_ids:
            videos = yt.get_videos(pl_id)
            videos = yt.enrich_videos(videos)
            
            # Find videos to delete
            if deleted_only:
                to_delete = [v for v in videos if v.is_deleted]
            else:
                to_delete = [v for v in videos if v.score < threshold]
            
            if not to_delete:
                continue
            
            total_found += len(to_delete)
            click.echo(f"\n📺  {pl_name}: {len(to_delete)} videos to delete")
            
            for v in to_delete[:5]:
                click.echo(f"   [{v.score:.3f}] {v.title[:45]}...")
            if len(to_delete) > 5:
                click.echo(f"   ... and {len(to_delete) - 5} more")
            
            if not dry_run:
                if auto or click.confirm(f"   Delete {len(to_delete)} from {pl_name}?"):
                    deleted = sum(1 for v in to_delete if yt.delete_video(v.playlist_item_id))
                    total_deleted += deleted
                    click.echo(f"   ✅  Deleted {deleted}/{len(to_delete)}")
    except QuotaExceededError:
        click.echo("\n⚠️   API quota exceeded! Resets at midnight PST.")
        click.echo(f"   Progress so far: {total_found} videos found")
    
    if dry_run:
        click.echo(f"\n🔍  DRY RUN - Found {total_found} videos to delete across all playlists")
    else:
        click.echo(f"\n✅  Total: Deleted {total_deleted}/{total_found} videos")


def _word_match(keyword: str, text: str) -> bool:
    """Check if keyword matches as a word (not substring).
    
    Examples:
        _word_match("black", "blackout") → False
        _word_match("black", "black lives") → True
        _word_match("ai", "ai explained") → True
        _word_match("ai", "said") → False
    """
    import re
    # Keywords with special chars (c++, c#, .net) - use simple contains
    if any(c in keyword for c in '+-#.'):
        return keyword in text
    
    # Use word boundaries for keywords <= 6 chars to avoid false positives
    # For very long keywords (>6 chars), allow substring match
    if len(keyword) <= 6:
        return bool(re.search(rf'\b{re.escape(keyword)}\b', text, re.IGNORECASE))
    else:
        return keyword in text


@click.command()
@click.option("--playlist", "-p", required=True, help="Source playlist name or ID")
@click.option("--rules", "-r", "rules_file", default="rules.yaml", 
              type=click.Path(exists=True), help="Rules file (YAML or JSON)")
@click.option("--dry-run", is_flag=True, help="Preview without moving")
def organize(playlist: str, rules_file: str, dry_run: bool):
    """Move videos to playlists based on keyword rules.
    
    Supports YAML (recommended) or JSON format.
    
    YAML format (rules.yaml):
    
    \b
    rules:
      - keywords: [python, django, flask]
        target: Python
      - keywords: [ai, ml, llm]
        target: AI-ML
    default: Unsorted
    
    Create/edit rules interactively with: yt rules add
    """
    import json
    import yaml
    from yt.rules import load_rules, rules_to_dict
    
    yt = YouTube()
    
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    # Load rules (YAML or JSON)
    rules_path = Path(rules_file)
    if rules_path.suffix in (".yaml", ".yml"):
        data = load_rules(rules_path)
        rules_dict = rules_to_dict(data)
    else:
        with open(rules_path) as f:
            rules_dict = json.load(f)
    
    click.echo(f"📋 Loaded {len(rules_dict)} rules from {rules_file}")
    
    # Resolve source playlist
    playlist_id = playlist
    if not playlist.startswith("PL"):
        resolved = yt.get_playlist_id_by_name(playlist)
        if resolved:
            playlist_id = resolved
            click.echo(f"📺 Source: {playlist}")
        else:
            click.echo(f"❌ Playlist '{playlist}' not found!")
            return
    
    # Resolve target playlists
    target_ids: dict[str, str] = {}
    for pattern, target_name in rules_dict.items():
        if target_name not in target_ids:
            if target_name.startswith("PL"):
                target_ids[target_name] = target_name
            else:
                tid = yt.get_playlist_id_by_name(target_name)
                if tid:
                    target_ids[target_name] = tid
                else:
                    click.echo(f"⚠️  Target playlist '{target_name}' not found - will skip")
    
    # Get videos
    click.echo("📊 Fetching videos...")
    videos = yt.get_videos(playlist_id)
    
    if not videos:
        click.echo("✅ Playlist is empty!")
        return
    
    click.echo(f"   Found {len(videos)} videos")
    
    # Match videos to targets
    moves: dict[str, list[Video]] = {}
    unmatched: list[Video] = []
    
    for video in videos:
        title_lower = video.title.lower()
        matched = False
        
        for pattern, target_name in rules_dict.items():
            if pattern == "_default":
                continue
            # Support | for OR patterns, use word boundaries
            keywords = [kw.strip() for kw in pattern.lower().split("|")]
            if any(_word_match(kw, title_lower) for kw in keywords):
                if target_name not in moves:
                    moves[target_name] = []
                moves[target_name].append(video)
                matched = True
                break
        
        if not matched:
            unmatched.append(video)
    
    # Handle _default
    if "_default" in rules_dict and unmatched:
        default_target = rules_dict["_default"]
        moves[default_target] = unmatched
    
    # Show plan
    click.echo(f"\n📦 Move plan:")
    for target_name, vids in moves.items():
        click.echo(f"   → {target_name}: {len(vids)} videos")
    if unmatched and "_default" not in rules_dict:
        click.echo(f"   ❓ Unmatched: {len(unmatched)} videos")
    
    if dry_run:
        click.echo("\n🔍 DRY RUN - No videos moved")
        # Show sample matches
        for target_name, vids in list(moves.items())[:3]:
            click.echo(f"\n   {target_name}:")
            for v in vids[:3]:
                click.echo(f"      • {v.title[:50]}...")
        return
    
    # Execute moves
    total_moved = 0
    for target_name, vids in moves.items():
        if target_name not in target_ids:
            click.echo(f"⚠️  Skipping {target_name} (not found)")
            continue
        
        tid = target_ids[target_name]
        click.echo(f"\n📺 Moving to {target_name}...")
        
        for v in vids:
            if yt.add_video(tid, v.video_id):
                total_moved += 1
    
    click.echo(f"\n✅ Moved {total_moved} videos to target playlists")
