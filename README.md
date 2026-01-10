# YouTube Playlist Manager

Manage your YouTube playlists - view stats, cleanup old videos, analyze quality, and organize with rules.

## Features

- ✅ List all your playlists
- ✅ View playlist statistics (video count, age distribution)
- ✅ Remove old videos from playlists
- ✅ Add videos to playlists by ID
- ✅ Watch Later archiving (via browser script)
- ✅ **Analyze** videos with quality scoring (views, engagement, recency, duration)
- ✅ **Prune** low-score or deleted/private videos
- ✅ **Organize** videos with keyword-based rules
- ✅ **Rules wizard** for interactive rule management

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

## Analyze & Prune

```bash
# Analyze playlist - score videos by quality (0.0 - 1.0)
yt analyze --playlist "Health" --top 20

# Analyze with keyword extraction
yt analyze --playlist "Science" --keywords

# Export as JSON
yt analyze --playlist "IT Talks" --json > report.json

# Prune deleted/private videos from a playlist
yt prune --playlist "Health" --deleted --dry-run

# Prune all low-score videos (score < 0.3)
yt prune --playlist "Health" --threshold 0.3

# Prune deleted videos from ALL playlists
yt prune --all --deleted --auto
```

### Scoring Algorithm

Videos are scored 0.0 - 1.0 based on:

| Component  | Weight | Description                              |
| ---------- | ------ | ---------------------------------------- |
| Popularity | 0-0.35 | log(views), 100K=0.2, 1M=0.3, 10M=0.35   |
| Engagement | 0-0.25 | Like ratio with diminishing returns      |
| Recency    | 0-0.25 | Exponential decay, halves every 365 days |
| Duration   | 0-0.15 | Bonus for long videos (60min+ = 0.15)    |

## Organize with Rules

```bash
# Preview organization (dry-run)
yt organize --playlist "WL-Archive" --rules rules.yaml --dry-run

# Execute organization
yt organize --playlist "WL-Archive" --rules rules.yaml

# Manage rules interactively
yt rules show
yt rules add
yt rules suggest  # Auto-generate from existing playlists
```

### Rules Format (YAML)

```yaml
rules:
  - keywords: [python, django, flask, fastapi]
    target: Python
  - keywords: [ai, llm, gpt, chatgpt, machine learning]
    target: AI-ML
  - keywords: [jordan peterson, psycholog]
    target: Psychology
default: Unsorted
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
  models.py       # Video, Playlist with scoring
  youtube.py      # YouTube API client + commands
  rules.py        # Rules wizard (show/add/edit/suggest)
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

| File               | Description                         |
| ------------------ | ----------------------------------- |
| `credentials.json` | OAuth2 credentials (don't commit!)  |
| `token.pickle`     | Cached auth token (don't commit!)   |
| `videos.json`      | Video IDs for batch operations      |
| `rules.yaml`       | Keyword→Playlist rules for organize |

## API Quota

YouTube Data API has a daily quota of 10,000 units (resets midnight PST).

| Operation            | Cost |
| -------------------- | ---- |
| playlists.list       | 1    |
| playlistItems.list   | 1    |
| videos.list          | 1    |
| playlistItems.insert | 50   |
| playlistItems.delete | 50   |

The tool handles quota errors gracefully and shows progress.
