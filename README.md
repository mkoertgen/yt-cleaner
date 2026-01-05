# YouTube Watch Later Cleaner

Automatically remove videos from your YouTube "Watch Later" playlist that were added more than 14 days ago.

## Features

- ✅ Works with your personal Google Account
- ✅ No unverified app issues
- ✅ Uses gcloud for authentication
- ✅ List videos in "Watch Later" playlist with their added dates
- ✅ Automatically remove videos older than configurable days
- ✅ Interactive mode: preview before deleting
- ✅ Dry-run mode: see what would be deleted without actually deleting

## How It Works

This app uses **gcloud authentication** - you authenticate **yourself** with Google, not the app.

1. Run `gcloud auth application-default login`
2. You log in with your personal Google account in the browser
3. Your credentials are stored locally
4. The app uses them to access your YouTube data

No OAuth2 verification needed!

## Setup

### 1. Install gcloud CLI

Download from: https://cloud.google.com/sdk/docs/install

### 2. Set up gcloud

```bash
gcloud init
gcloud auth application-default login
```

This:
- Initializes gcloud with your Google Cloud project
- Opens your browser for personal authentication
- Stores credentials locally

### 3. Enable YouTube Data API

Go to [Google Cloud Console](https://console.cloud.google.com/):
1. Select your project
2. Enable "YouTube Data API v3"

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## Usage

### Statistics (Get playlist overview)
```bash
python yt_cleaner.py stats
```
Shows total videos, breakdown by age, and oldest videos from Watch Later.

For a specific playlist:
```bash
python yt_cleaner.py stats --playlist PLxxxxx
```

### Cleanup (Remove old videos)
```bash
python yt_cleaner.py cleanup --days 14
```
Removes videos older than 14 days from Watch Later. You'll be asked for confirmation.

For a specific playlist:
```bash
python yt_cleaner.py cleanup --playlist PLxxxxx --days 14
```

**Options:**
- `--days N`: Set age threshold in days (default: 14)
- `--playlist ID`: Target playlist ID (default: WL for Watch Later)
- `--dry-run`: Preview what would be deleted without actually deleting
- `--auto`: Delete without asking for confirmation (use with caution!)

**Examples:**
```bash
# Stats for Watch Later
python yt_cleaner.py stats

# Stats for a specific playlist
python yt_cleaner.py stats --playlist PLxxxxx

# Preview deletion for 30 days
python yt_cleaner.py cleanup --days 30 --dry-run

# Auto-delete from specific playlist (no confirmation)
python yt_cleaner.py cleanup --playlist PLxxxxx --days 14 --auto
```

## Finding Your Playlist ID

1. Open your playlist on YouTube
2. Look at the URL: `youtube.com/playlist?list=PLxxxxx`
3. Copy the `PLxxxxx` part

## Files

- `yt_cleaner.py` - Main script
- `requirements.txt` - Python dependencies

## Troubleshooting

**"Could not automatically determine credentials"**: Run `gcloud auth application-default login` again

**"YouTube Data API not enabled"**: Go to Google Cloud Console, enable the API for your project

**"Quota exceeded"**: YouTube API has rate limits. Wait 24 hours or upgrade your quota
