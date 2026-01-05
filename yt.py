#!/usr/bin/env python3
"""
YouTube Playlist Manager

Manage your YouTube playlists - view stats, cleanup old videos, and more.
Uses YouTube Data API v3 with OAuth2 Desktop App authentication.

Setup:
  1. Create OAuth2 Desktop App credentials in Google Cloud Console
  2. Save as credentials.json in this directory
  3. Run: python yt.py playlists
  4. Browser opens for one-time authorization

Commands:
  python yt.py playlists                    - List all playlists
  python yt.py stats --playlist <ID>        - Show playlist statistics
  python yt.py cleanup --playlist <ID>      - Remove old videos
"""

import os
import pickle
import click
from datetime import datetime, timedelta
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# YouTube API scopes
SCOPES = ['https://www.googleapis.com/auth/youtube']
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.pickle'


def authenticate():
    """Authenticate with YouTube API using OAuth2 Desktop App flow.
    
    First run: Opens browser for authorization
    Subsequent runs: Uses cached token
    """
    creds = None
    
    # Load cached token if exists
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)
    
    # If no valid credentials, get new ones
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                click.echo(f"❌ Missing {CREDENTIALS_FILE}")
                click.echo("\nSetup OAuth2 Desktop App:")
                click.echo("  1. Go to Google Cloud Console")
                click.echo("  2. Create OAuth2 Desktop App credentials")
                click.echo("  3. Download JSON and save as credentials.json")
                return None
            
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save token for next time
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
    
    try:
        youtube = build('youtube', 'v3', credentials=creds)
        return youtube
    except Exception as e:
        click.echo(f"❌ Authentication failed: {e}")
        return None


def get_playlist_videos(youtube_service, playlist_id, max_results=50):
    """Get videos from a playlist with their added dates."""
    videos = []
    next_page_token = None
    
    click.echo(f"📺 Fetching playlist {playlist_id}...\n")
    
    while True:
        try:
            request = youtube_service.playlistItems().list(
                playlistId=playlist_id,
                part='snippet,id',
                maxResults=min(max_results, 50),
                pageToken=next_page_token,
                fields='items(id,snippet(publishedAt,title,resourceId(videoId))),nextPageToken,pageInfo'
            )
            
            response = request.execute()
            
            for item in response.get('items', []):
                video_info = {
                    'playlist_item_id': item['id'],
                    'video_id': item['snippet']['resourceId']['videoId'],
                    'title': item['snippet']['title'],
                    'added_date': datetime.fromisoformat(
                        item['snippet']['publishedAt'].replace('Z', '+00:00')
                    ).replace(tzinfo=None),
                }
                videos.append(video_info)
            
            next_page_token = response.get('nextPageToken')
            if not next_page_token:
                break
        except Exception as e:
            click.echo(f"❌ Error accessing playlist: {e}")
            click.echo("\n💡 Troubleshooting:")
            click.echo("   • For Watch Later (WL): Delete token.pickle and re-authenticate")
            click.echo("   • Make sure playlist ID is correct")
            return videos
    
    return videos


def filter_old_videos(videos, days=14):
    """Filter videos older than N days."""
    cutoff_date = datetime.now() - timedelta(days=days)
    old_videos = [v for v in videos if v['added_date'] < cutoff_date]
    return old_videos


def format_date(dt):
    """Format datetime for display."""
    return dt.strftime('%Y-%m-%d %H:%M')


def display_videos(videos, title="Videos"):
    """Display video list in a nice format."""
    if not videos:
        click.echo(f"   (no videos)")
        return
    
    click.echo(f"\n   {title}:")
    for i, v in enumerate(videos, 1):
        days_ago = (datetime.now() - v['added_date']).days
        click.echo(f"   {i}. {v['title'][:60]}")
        click.echo(f"      Added: {format_date(v['added_date'])} ({days_ago} days ago)")


def delete_videos(youtube_service, videos, dry_run=False):
    """Delete videos from playlist."""
    if not videos:
        click.echo("\n✅ No videos to delete")
        return
    
    display_videos(videos, f"Videos to delete ({len(videos)})")
    
    if dry_run:
        click.echo("\n🔍 DRY RUN MODE - No videos actually deleted")
        return
    
    click.echo("\n⚠️  These videos will be permanently removed from Watch Later!")
    response = click.confirm("Continue?", default=False)
    
    if not response:
        click.echo("❌ Deletion cancelled")
        return
    
    deleted = 0
    failed = 0
    
    click.echo(f"\n🗑️  Deleting {len(videos)} videos...\n")
    
    for video in videos:
        try:
            youtube_service.playlistItems().delete(
                id=video['playlist_item_id']
            ).execute()
            deleted += 1
            click.echo(f"   ✓ Deleted: {video['title'][:50]}")
        except Exception as e:
            failed += 1
            click.echo(f"   ✗ Failed: {video['title'][:50]} ({str(e)[:40]})")
    
    click.echo(f"\n✅ Deleted: {deleted} videos")
    if failed > 0:
        click.echo(f"❌ Failed: {failed} videos")


@click.group()
def cli():
    """🎬 YouTube Playlist Manager - Manage your YouTube playlists"""
    pass


@cli.command()
@click.option('--days', type=int, default=14, help='Remove videos older than N days (default: 14)')
@click.option('--playlist', default='WL', help='Playlist ID (default: WL for Watch Later)')
@click.option('--dry-run', is_flag=True, help='Preview without actually deleting')
@click.option('--auto', is_flag=True, help='Delete without confirmation')
def cleanup(days, playlist, dry_run, auto):
    """Remove old videos from a playlist"""
    click.echo("=" * 60)
    click.echo("🗑️  CLEANUP")
    click.echo("=" * 60)
    
    # Authenticate
    youtube = authenticate()
    if not youtube:
        return
    
    # Get videos
    all_videos = get_playlist_videos(youtube, playlist)
    click.echo(f"✅ Found {len(all_videos)} videos\n")
    
    # Filter old videos
    old_videos = filter_old_videos(all_videos, days=days)
    click.echo(f"📊 Videos older than {days} days: {len(old_videos)}")
    
    if not old_videos:
        click.echo("\n✅ Nothing to delete!")
        return
    
    # Display summary and delete
    if auto:
        click.echo("\n⚙️  AUTO MODE - Deleting without confirmation...")
        delete_videos(youtube, old_videos, dry_run=dry_run)
    else:
        delete_videos(youtube, old_videos, dry_run=dry_run)
    
    click.echo("\n" + "=" * 60)


@cli.command()
@click.option('--playlist', default='WL', help='Playlist ID (default: WL for Watch Later)')
def stats(playlist):
    """Show statistics about a playlist"""
    click.echo("=" * 60)
    click.echo("📊 STATISTICS")
    click.echo("=" * 60)
    
    # Authenticate
    youtube = authenticate()
    if not youtube:
        return
    
    # Get videos
    all_videos = get_playlist_videos(youtube, playlist)
    
    if not all_videos:
        click.echo("\n✅ Playlist is empty!")
        return
    
    click.echo(f"\n📺 Total videos: {len(all_videos)}")
    
    # Calculate statistics by age ranges
    now = datetime.now()
    
    # Count videos in each range
    today = len([v for v in all_videos if v['added_date'].date() == now.date()])
    last_7 = len([v for v in all_videos if (now - v['added_date']).days <= 7])
    last_14 = len([v for v in all_videos if (now - v['added_date']).days <= 14])
    last_30 = len([v for v in all_videos if (now - v['added_date']).days <= 30])
    last_90 = len([v for v in all_videos if (now - v['added_date']).days <= 90])
    older = len([v for v in all_videos if (now - v['added_date']).days > 90])
    
    click.echo("\n📊 Age distribution:")
    if today > 0:
        click.echo(f"   • Today: {today}")
    click.echo(f"   • Last 7 days: {last_7}")
    click.echo(f"   • Last 14 days: {last_14}")
    click.echo(f"   • Last 30 days: {last_30}")
    click.echo(f"   • Last 90 days: {last_90}")
    if older > 0:
        click.echo(f"   • Older than 90 days: {older}")
    
    # Show oldest videos
    sorted_videos = sorted(all_videos, key=lambda v: v['added_date'])
    click.echo(f"\n🕐 Oldest videos:")
    for v in sorted_videos[:5]:
        days_ago = (now - v['added_date']).days
        click.echo(f"   • {v['title'][:50]} ({days_ago} days old)")
    
    click.echo("\n" + "=" * 60)


@cli.command()
def playlists():
    """Show all your playlists and their IDs"""
    click.echo("=" * 60)
    click.echo("📋 YOUR PLAYLISTS")
    click.echo("=" * 60)
    
    youtube = authenticate()
    if not youtube:
        return
    
    try:
        # List user's custom playlists
        request = youtube.playlists().list(
            part='snippet',
            mine=True,
            maxResults=50
        )
        
        found_any = False
        while request:
            response = request.execute()
            
            for item in response.get('items', []):
                found_any = True
                playlist_id = item['id']
                title = item['snippet']['title']
                description = item['snippet']['description'][:60] if item['snippet']['description'] else ''
                click.echo(f"\n   📺 {title}")
                click.echo(f"      ID: {playlist_id}")
                if description:
                    click.echo(f"      {description}")
            
            request = youtube.playlists().list_next(request, response)
        
        if not found_any:
            click.echo("   (no playlists)")
    
    except Exception as e:
        click.echo(f"❌ Error: {e}")
    
    click.echo("\n" + "=" * 60)


if __name__ == '__main__':
    cli()
