# YouTube Playlist Manager

Manage your YouTube playlists - view stats, cleanup old videos, and archive Watch Later.

## Features

- ✅ List all your playlists
- ✅ View playlist statistics (video count, age distribution)
- ✅ Remove old videos from playlists
- ✅ Add videos to playlists by ID
- ✅ Watch Later archiving (via browser script)

## ⚠️ Watch Later Limitation

Google has disabled API access to Watch Later (`WL`) and History (`HL`) playlists.
Use the browser console script (`scripts/wl-extract.js`) as workaround.

## Installation

```bash
# Install package
pip install --user -e .

# With dev dependencies
pip install --user -e ".[dev]"
```

## Setup (OAuth2)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project and enable "YouTube Data API v3"
3. Create OAuth2 Desktop App credentials
4. Download JSON and save as `credentials.json`
5. Add yourself as Test User in OAuth consent screen

First run opens browser for authorization. Token is cached in `token.pickle`.

## Usage

```bash
# List all playlists
yt playlists

# Show playlist statistics
yt stats --playlist PLxxx

# Remove videos older than 14 days (preview)
yt cleanup --playlist PLxxx --days 14 --dry-run

# Remove videos older than 14 days
yt cleanup --playlist PLxxx --days 14

# Add videos to playlist from JSON file
yt add --playlist "WL-Archive" --file videos.json

# Add videos by ID
yt add --playlist "WL-Archive" --ids "id1,id2,id3"
```

## Watch Later Archiving

Since the YouTube API blocks Watch Later access, use the browser script:

### Step 1: Extract Video IDs

1. Go to https://www.youtube.com/playlist?list=WL
2. Sort by "Date added (oldest)"
3. Scroll down to load videos
4. Open DevTools (F12) → Console
5. Paste contents of `scripts/wl-extract.js`
6. Run: `extractWL(50)` (or any count)
7. Copy the JSON array to `videos.json`

### Step 2: Add to Archive Playlist

```bash
yt add --playlist "WL-Archive" --file videos.json
```

### Step 3: Remove from Watch Later

```js
removeWL(50)  // Removes same count as extracted
```

## Development

```bash
# Install with dev dependencies
pip install --user -e ".[dev]"

# Run tests
pytest

# Run tests with coverage
pytest --cov
```

## Project Structure

```
yt/
  cli.py          # Main CLI entry point
  config.py       # Settings (pydantic-settings)
  models.py       # Video, Playlist (Pydantic)
  youtube.py      # YouTube API client + commands
scripts/
  wl-extract.js   # Browser script for Watch Later
tests/
  test_*.py       # Unit tests
```

## Configuration

Settings via `.env` file or environment variables (prefix: `YT_`):

```bash
YT_CREDENTIALS_FILE=credentials.json
YT_TOKEN_FILE=token.pickle
YT_DEFAULT_DAYS=14
YT_DEFAULT_PLAYLIST=PLxxx
```

## Files

| File               | Description                        |
| ------------------ | ---------------------------------- |
| `credentials.json` | OAuth2 credentials (don't commit!) |
| `token.pickle`     | Cached auth token (don't commit!)  |
| `videos.json`      | Video IDs for batch operations     |
