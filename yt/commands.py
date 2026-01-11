"""Click CLI commands - thin controllers."""

import json as json_lib
import re
from collections import Counter
from pathlib import Path
from typing import Optional

import click

from yt.api import YouTube, QuotaExceededError
from yt.config import settings
from yt.models import Video


def _word_match(keyword: str, text: str) -> bool:
    """Check if keyword matches as a word (not substring)."""
    if any(c in keyword for c in '+-#.'):
        return keyword in text
    if len(keyword) <= 6:
        return bool(re.search(rf'\b{re.escape(keyword)}\b', text, re.IGNORECASE))
    return keyword in text


def _resolve_playlist(yt: YouTube, playlist: str) -> tuple[Optional[str], str]:
    """Resolve playlist name to ID. Returns (playlist_id, display_name)."""
    if playlist.startswith("PL"):
        return playlist, playlist
    resolved = yt.get_playlist_id_by_name(playlist)
    return resolved, playlist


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
@click.option("--ids", "-i", help="Comma-separated video IDs")
@click.option("--dry-run", is_flag=True, help="Preview without adding")
def add(playlist: str, file_path: str | None, ids: str | None, dry_run: bool):
    """Add videos to a playlist by video ID."""
    if not file_path and not ids:
        click.echo("❌ Provide either --file or --ids!")
        return
    
    yt = YouTube()
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    playlist_id, name = _resolve_playlist(yt, playlist)
    if not playlist_id:
        click.echo(f"❌ Playlist '{name}' not found!")
        return
    click.echo(f"📺 Playlist: {name} ({playlist_id})")
    
    if file_path:
        video_ids = json_lib.loads(Path(file_path).read_text().strip())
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
    
    added = errors = 0
    for vid in video_ids:
        if yt.add_video(playlist_id, vid):
            added += 1
            click.echo(f"   ✅ {vid}")
        else:
            errors += 1
            click.echo(f"   ❌ {vid} (failed)")
    
    click.echo(f"\n✅ Added {added}/{len(video_ids)} videos")
    if errors:
        click.echo(f"   ⚠️  {errors} failed (may already exist or be unavailable)")


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist name or ID")
@click.option("--top", "-n", default=20, help="Show top N videos by score")
@click.option("--keywords", "-k", is_flag=True, help="Show keyword analysis")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def analyze(playlist: str, top: int, keywords: bool, as_json: bool):
    """Analyze videos in a playlist (views, likes, score)."""
    yt = YouTube()
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    playlist_id, name = _resolve_playlist(yt, playlist)
    if not playlist_id:
        click.echo(f"❌  Playlist '{name}' not found!")
        return
    click.echo(f"📺  Playlist: {name}")
    
    click.echo("📊  Fetching video data...")
    videos = yt.get_videos(playlist_id)
    if not videos:
        click.echo("✅ Playlist is empty!")
        return
    
    click.echo(f"   Found {len(videos)} videos, enriching with stats...")
    videos = yt.enrich_videos(videos)
    videos_sorted = sorted(videos, key=lambda v: v.score, reverse=True)
    
    if as_json:
        data = [
            {
                "video_id": v.video_id, "title": v.title, "score": v.score,
                "views": v.view_count, "likes": v.like_count, "days_old": v.days_old,
                "channel": v.channel_title, "keywords": v.extract_keywords(),
            }
            for v in videos_sorted
        ]
        click.echo(json_lib.dumps(data, indent=2))
        return
    
    scores = [v.score for v in videos]
    avg_score = sum(scores) / len(scores) if scores else 0
    deleted_count = len([v for v in videos if v.is_deleted])
    
    click.echo(f"\n📈  Score Distribution (0.0 - 1.0):")
    click.echo(f"   Average: {avg_score:.3f}  |  Best: {max(scores):.3f}  |  Worst: {min(scores):.3f}")
    
    excellent = len([s for s in scores if s >= 0.7])
    good = len([s for s in scores if 0.5 <= s < 0.7])
    okay = len([s for s in scores if 0.3 <= s < 0.5])
    poor = len([s for s in scores if 0 < s < 0.3])
    
    click.echo(f"\n   🌟 Excellent (0.7+): {excellent}  |  ✅ Good (0.5-0.7): {good}")
    click.echo(f"   😐 Okay (0.3-0.5): {okay}  |  ⚠️ Poor (<0.3): {poor}")
    if deleted_count:
        click.echo(f"   🗑️ Deleted/Private: {deleted_count}")
    
    click.echo(f"\n🏆  Top {top} Videos:")
    for i, v in enumerate(videos_sorted[:top], 1):
        views_str = f"{v.view_count:,}" if v.view_count else "?"
        dur_str = f"{v.duration_minutes:.0f}min" if v.duration_seconds else "?"
        click.echo(f"   {i:2}. [{v.score:.3f}] {v.title[:40]}...")
        click.echo(f"       👁️ {views_str} | ⏱️ {dur_str} | 📅 {v.days_old}d | 📺 {v.channel_title or '?'}")
    
    if keywords:
        click.echo(f"\n🏷️  Keyword Analysis:")
        all_keywords = [kw for v in videos for kw in v.extract_keywords()]
        if all_keywords:
            for kw, count in Counter(all_keywords).most_common(15):
                click.echo(f"   {kw}: {count}")
        else:
            click.echo("   No keywords found")
    
    deleted_videos = [v for v in videos if v.is_deleted]
    poor_videos = [v for v in videos_sorted if 0 < v.score < 0.3]
    
    if deleted_videos:
        click.echo(f"\n🗑️  Deleted/Private videos ({len(deleted_videos)}):")
        for v in deleted_videos[:5]:
            click.echo(f"   • {v.title} (id: {v.video_id})")
        click.echo(f"\n   💡 Run: yt prune -p \"{name}\" --deleted")
    
    if poor_videos:
        click.echo(f"\n⚠️  Low-score candidates ({len(poor_videos)} videos):")
        for v in poor_videos[:5]:
            click.echo(f"   [{v.score:.3f}] {v.title[:50]}...")


@click.command()
@click.option("--playlist", "-p", default=None, help="Playlist name or ID")
@click.option("--all", "all_playlists", is_flag=True, help="Process all playlists")
@click.option("--threshold", "-t", default=0.3, type=float, help="Score threshold (0.0-1.0)")
@click.option("--deleted", "deleted_only", is_flag=True, help="Only unavailable videos")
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
    
    if all_playlists:
        playlist_ids = [(p.id, p.title) for p in yt.get_playlists()]
        click.echo(f"📋  Processing {len(playlist_ids)} playlists...")
    else:
        playlist_id, name = _resolve_playlist(yt, playlist)
        if not playlist_id:
            click.echo(f"❌  Playlist '{name}' not found!")
            return
        playlist_ids = [(playlist_id, name)]
    
    total_deleted = total_found = 0
    
    try:
        for pl_id, pl_name in playlist_ids:
            videos = yt.get_videos(pl_id)
            # Only enrich if we need scores (not for --deleted)
            if not deleted_only:
                videos = yt.enrich_videos(videos)
            to_delete = [v for v in videos if v.is_deleted] if deleted_only else [v for v in videos if v.score < threshold]
            
            if not to_delete:
                continue
            
            total_found += len(to_delete)
            click.echo(f"\n📺  {pl_name}: {len(to_delete)} videos to delete")
            for v in to_delete[:5]:
                click.echo(f"   [{v.score:.3f}] {v.title[:45]}...")
            if len(to_delete) > 5:
                click.echo(f"   ... and {len(to_delete) - 5} more")
            
            if not dry_run and (auto or click.confirm(f"   Delete {len(to_delete)} from {pl_name}?")):
                deleted = sum(1 for v in to_delete if yt.delete_video(v.playlist_item_id))
                total_deleted += deleted
                click.echo(f"   ✅  Deleted {deleted}/{len(to_delete)}")
    except QuotaExceededError:
        click.echo("\n⚠️  API quota exceeded! Resets at midnight PST.")
        click.echo(f"   Progress so far: {total_found} videos found")
    
    if dry_run:
        click.echo(f"\n🔍  DRY RUN - Found {total_found} videos to delete")
    else:
        click.echo(f"\n✅  Total: Deleted {total_deleted}/{total_found} videos")


@click.command()
@click.option("--playlist", "-p", required=True, help="Source playlist name or ID")
@click.option("--rules", "-r", "rules_file", default="rules.yaml", type=click.Path(exists=True))
@click.option("--dry-run", is_flag=True, help="Preview without moving")
def organize(playlist: str, rules_file: str, dry_run: bool):
    """Move videos to playlists based on keyword rules."""
    import yaml
    from yt.rules import load_rules, rules_to_dict
    
    yt = YouTube()
    if not yt.authenticate():
        click.echo("❌ Authentication failed.")
        return
    
    rules_path = Path(rules_file)
    if rules_path.suffix in (".yaml", ".yml"):
        rules_dict = rules_to_dict(load_rules(rules_path))
    else:
        with open(rules_path) as f:
            rules_dict = json_lib.load(f)
    
    click.echo(f"📋 Loaded {len(rules_dict)} rules from {rules_file}")
    
    playlist_id, name = _resolve_playlist(yt, playlist)
    if not playlist_id:
        click.echo(f"❌ Playlist '{name}' not found!")
        return
    click.echo(f"📺 Source: {name}")
    
    # Resolve targets
    target_ids: dict[str, str] = {}
    for pattern, target_name in rules_dict.items():
        if target_name not in target_ids:
            tid, _ = _resolve_playlist(yt, target_name)
            if tid:
                target_ids[target_name] = tid
            else:
                click.echo(f"⚠️ Target '{target_name}' not found - will skip")
    
    click.echo("📊 Fetching videos...")
    videos = yt.get_videos(playlist_id)
    if not videos:
        click.echo("✅ Playlist is empty!")
        return
    click.echo(f"   Found {len(videos)} videos")
    
    # Match
    moves: dict[str, list[Video]] = {}
    unmatched: list[Video] = []
    
    for video in videos:
        title_lower = video.title.lower()
        matched = False
        for pattern, target_name in rules_dict.items():
            if pattern == "_default":
                continue
            keywords = [kw.strip() for kw in pattern.lower().split("|")]
            if any(_word_match(kw, title_lower) for kw in keywords):
                moves.setdefault(target_name, []).append(video)
                matched = True
                break
        if not matched:
            unmatched.append(video)
    
    if "_default" in rules_dict and unmatched:
        moves[rules_dict["_default"]] = unmatched
    
    click.echo(f"\n📦 Move plan:")
    for target_name, vids in moves.items():
        click.echo(f"   → {target_name}: {len(vids)} videos")
    if unmatched and "_default" not in rules_dict:
        click.echo(f"   ❓ Unmatched: {len(unmatched)} videos")
    
    if dry_run:
        click.echo("\n🔍 DRY RUN - No videos moved")
        for target_name, vids in list(moves.items())[:3]:
            click.echo(f"\n   {target_name}:")
            for v in vids[:3]:
                click.echo(f"      • {v.title[:50]}...")
        return
    
    total_moved = 0
    for target_name, vids in moves.items():
        if target_name not in target_ids:
            continue
        click.echo(f"\n📺 Moving to {target_name}...")
        for v in vids:
            if yt.add_video(target_ids[target_name], v.video_id):
                total_moved += 1
    
    click.echo(f"\n✅ Moved {total_moved} videos to target playlists")


@click.command()
@click.option("--playlist", "-p", required=True, help="Playlist name or ID to rename")
@click.option("--to", "new_name", required=True, help="New name for the playlist")
def rename(playlist: str, new_name: str):
    """Rename a playlist."""
    yt = YouTube()
    if not yt.authenticate():
        click.echo("❌  Authentication failed.")
        return
    
    playlist_id, old_name = _resolve_playlist(yt, playlist)
    if not playlist_id:
        click.echo(f"❌  Playlist '{old_name}' not found!")
        return
    
    click.echo(f"📝  Renaming: {old_name} → {new_name}")
    
    try:
        if yt.rename_playlist(playlist_id, new_name):
            click.echo(f"✅  Renamed successfully!")
        else:
            click.echo(f"❌  Failed to rename playlist")
    except QuotaExceededError:
        click.echo("⚠️  API quota exceeded! Resets at midnight PST.")


@click.command()
@click.option("--playlist", "-p", required=True, help="Source playlist to merge FROM")
@click.option("--into", "target", required=True, help="Target playlist to merge INTO")
@click.option("--delete-source", is_flag=True, help="Delete source playlist after merge")
@click.option("--dry-run", is_flag=True, help="Preview without merging")
def merge(playlist: str, target: str, delete_source: bool, dry_run: bool):
    """Merge all videos from one playlist into another."""
    yt = YouTube()
    if not yt.authenticate():
        click.echo("❌  Authentication failed.")
        return
    
    source_id, source_name = _resolve_playlist(yt, playlist)
    if not source_id:
        click.echo(f"❌  Source playlist '{source_name}' not found!")
        return
    
    target_id, target_name = _resolve_playlist(yt, target)
    if not target_id:
        click.echo(f"❌  Target playlist '{target_name}' not found!")
        return
    
    click.echo(f"📊  Fetching videos from '{source_name}'...")
    videos = yt.get_videos(source_id)
    
    if not videos:
        click.echo(f"✅  Source playlist is empty, nothing to merge.")
        return
    
    click.echo(f"   Found {len(videos)} videos to merge into '{target_name}'")
    
    if dry_run:
        click.echo(f"\n🔍  DRY RUN - Would merge {len(videos)} videos")
        for v in videos[:10]:
            click.echo(f"   • {v.title[:50]}...")
        if len(videos) > 10:
            click.echo(f"   ... and {len(videos) - 10} more")
        return
    
    if not click.confirm(f"\nMerge {len(videos)} videos from '{source_name}' into '{target_name}'?"):
        click.echo("❌  Cancelled")
        return
    
    click.echo(f"\n📦  Merging into '{target_name}'...")
    added = sum(1 for v in videos if yt.add_video(target_id, v.video_id))
    click.echo(f"   ✅  Added {added}/{len(videos)} videos")
    
    if delete_source and added > 0:
        click.echo(f"\n🗑️  Removing videos from '{source_name}'...")
        deleted = sum(1 for v in videos if yt.delete_video(v.playlist_item_id))
        click.echo(f"   ✅  Removed {deleted}/{len(videos)} videos")
    
    click.echo(f"\n✅  Merge complete!")
