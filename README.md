# YouTube Watch Later Cleaner

Automatically remove videos from your YouTube "Watch Later" playlist that were added more than 14 days ago.

## Features

- Connect to YouTube via OAuth2
- List videos in "Watch Later" playlist with their added dates
- Automatically remove videos older than 14 days
- Interactive mode: preview before deleting
- Dry-run mode: see what would be deleted without actually deleting

## Setup

### 1. Google Cloud Project Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable **YouTube Data API v3**
4. Create OAuth2 credentials (Desktop Application)
5. Download credentials as JSON → save as `credentials.json` in project root

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run

```bash
python yt_cleaner.py
```

First run will prompt for YouTube authorization.

## Usage

### Interactive Mode (Default)
```bash
python yt_cleaner.py
```
Shows videos to delete, asks for confirmation.

### Dry Run (Preview Only)
```bash
python yt_cleaner.py --dry-run
```
Shows what would be deleted without actually deleting.

### Automatic Mode (No Confirmation)
```bash
python yt_cleaner.py --auto
```
Deletes without asking (use with caution!)

### Custom Days Threshold
```bash
python yt_cleaner.py --days 7
```
Remove videos older than 7 days instead of 14.

## Files

- `yt_cleaner.py` - Main script
- `requirements.txt` - Python dependencies
- `credentials.json` - YouTube OAuth2 credentials (created after first run)
- `token.pickle` - Cached authentication token (created after first run)

## Safety

- Always run with `--dry-run` first to see what will be deleted
- Videos are permanently deleted from playlist (not recoverable)
- Script asks for confirmation before deletion

## Troubleshooting

**"Invalid authentication" error**: Delete `token.pickle` and re-run to re-authenticate.

**"YouTube Data API not enabled"**: Go to Google Cloud Console, enable the API for your project.

**"Quota exceeded"**: YouTube API has rate limits. Wait 24 hours or upgrade your quota.
