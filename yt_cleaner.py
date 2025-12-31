#!/usr/bin/env python3
"""
YouTube Watch Later Cleaner

Removes videos from your "Watch Later" playlist that were added more than N days ago.
Uses YouTube Data API v3 with OAuth2 authentication.
"""

import os
import pickle
import argparse
from datetime import datetime, timedelta
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# YouTube API scopes
SCOPES = ['https://www.googleapis.com/auth/youtube']
CREDENTIALS_FILE = 'credentials.json'
TOKEN_FILE = 'token.pickle'
WATCH_LATER_PLAYLIST_ID = 'WL'  # Special ID for Watch Later


def authenticate():
    """Authenticate with YouTube API and return service object."""
    creds = None
    
    # Load cached credentials
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)
    
    # Refresh or create new credentials
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print("❌ credentials.json not found!")
                print("\nSetup instructions:")
                print("1. Go to https://console.cloud.google.com/")
                print("2. Create a new project")
                print("3. Enable YouTube Data API v3")
                print("4. Create OAuth2 Desktop credentials")
                print("5. Download as JSON and save as 'credentials.json'")
                return None
            
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save credentials for next run
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
    
    return build('youtube', 'v3', credentials=creds)


def get_watch_later_videos(youtube_service, max_results=50):
    """Get videos from Watch Later playlist with their added dates."""
    videos = []
    next_page_token = None
    
    print(f"📺 Fetching Watch Later playlist...\n")
    
    while True:
        request = youtube_service.playlistItems().list(
            playlistId=WATCH_LATER_PLAYLIST_ID,
            part='snippet,id',
            maxResults=min(max_results, 50),
            pageToken=next_page_token,
            fields='items(id,snippet(publishedAt,title,resourceId(videoId))),nextPageToken'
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
        print(f"   (no videos)")
        return
    
    print(f"\n   {title}:")
    for i, v in enumerate(videos, 1):
        days_ago = (datetime.now() - v['added_date']).days
        print(f"   {i}. {v['title'][:60]}")
        print(f"      Added: {format_date(v['added_date'])} ({days_ago} days ago)")


def delete_videos(youtube_service, videos, dry_run=False):
    """Delete videos from playlist."""
    if not videos:
        print("\n✅ No videos to delete")
        return
    
    display_videos(videos, f"Videos to delete ({len(videos)})")
    
    if dry_run:
        print("\n🔍 DRY RUN MODE - No videos actually deleted")
        return
    
    print("\n⚠️  These videos will be permanently removed from Watch Later!")
    response = input("Continue? (yes/no): ").strip().lower()
    
    if response != 'yes':
        print("❌ Deletion cancelled")
        return
    
    deleted = 0
    failed = 0
    
    print(f"\n🗑️  Deleting {len(videos)} videos...\n")
    
    for video in videos:
        try:
            youtube_service.playlistItems().delete(
                id=video['playlist_item_id']
            ).execute()
            deleted += 1
            print(f"   ✓ Deleted: {video['title'][:50]}")
        except Exception as e:
            failed += 1
            print(f"   ✗ Failed: {video['title'][:50]} ({str(e)[:40]})")
    
    print(f"\n✅ Deleted: {deleted} videos")
    if failed > 0:
        print(f"❌ Failed: {failed} videos")


def main():
    parser = argparse.ArgumentParser(
        description='Remove old videos from YouTube Watch Later playlist'
    )
    parser.add_argument(
        '--days', type=int, default=14,
        help='Remove videos older than N days (default: 14)'
    )
    parser.add_argument(
        '--dry-run', action='store_true',
        help='Preview what would be deleted without actually deleting'
    )
    parser.add_argument(
        '--auto', action='store_true',
        help='Delete without asking for confirmation (use with caution!)'
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🎬 YouTube Watch Later Cleaner")
    print("=" * 60)
    
    # Authenticate
    youtube = authenticate()
    if not youtube:
        return
    
    # Get videos
    all_videos = get_watch_later_videos(youtube)
    print(f"✅ Found {len(all_videos)} videos in Watch Later")
    
    # Filter old videos
    old_videos = filter_old_videos(all_videos, days=args.days)
    print(f"📊 Videos older than {args.days} days: {len(old_videos)}")
    
    if not old_videos:
        print("\n✅ Nothing to delete!")
        return
    
    # Display summary
    display_videos(old_videos, f"Videos to delete ({len(old_videos)})")
    
    # Delete
    if args.auto:
        print("\n⚙️  AUTO MODE - Deleting without confirmation...")
        delete_videos(youtube, old_videos, dry_run=args.dry_run)
    elif args.dry_run:
        print("\n🔍 DRY RUN MODE - No videos actually deleted")
    else:
        delete_videos(youtube, old_videos, dry_run=args.dry_run)
    
    print("\n" + "=" * 60)


if __name__ == '__main__':
    main()
