"""Video and Playlist models."""

import math
import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, computed_field


class Video(BaseModel):
    """Represents a video in a playlist."""
    
    playlist_item_id: str
    video_id: str
    title: str
    added_date: datetime
    
    # Optional stats (from videos().list API)
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    channel_title: Optional[str] = None
    duration: Optional[str] = None  # ISO 8601 duration (PT1H2M3S)
    
    @computed_field  # type: ignore[prop-decorator]
    @property
    def days_old(self) -> int:
        """Return how many days ago this video was added."""
        return (datetime.now() - self.added_date).days
    
    def is_older_than(self, days: int) -> bool:
        """Check if video was added more than N days ago."""
        return self.days_old > days
    
    @property
    def duration_seconds(self) -> int:
        """Parse ISO 8601 duration (PT1H2M3S) to seconds."""
        if not self.duration:
            return 0
        
        match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', self.duration)
        if not match:
            return 0
        
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)
        return hours * 3600 + minutes * 60 + seconds
    
    @property
    def duration_minutes(self) -> float:
        """Duration in minutes."""
        return self.duration_seconds / 60
    
    @property
    def is_deleted(self) -> bool:
        """Check if video is deleted/private (no stats available)."""
        return self.view_count is None or self.title in ("Deleted video", "Private video")
    
    @computed_field  # type: ignore[prop-decorator]
    @property
    def score(self) -> float:
        """
        Normalized quality score (0.0 - 1.0). Higher = better.
        
        Components (logarithmic, scaled to reach ~0.8 for excellent content):
        - Popularity: log(views) normalized (0-0.35)
        - Engagement: like ratio (0-0.25)
        - Recency: decay over time (0-0.25)
        - Duration bonus: long videos = more value (0-0.15)
        
        Typical scores:
        - 0.8+ = Excellent (viral + recent + long + engaging)
        - 0.6-0.8 = Good (popular or recent quality content)
        - 0.4-0.6 = Okay (older content, niche)
        - <0.4 = Poor (very old, low engagement)
        """
        if self.is_deleted:
            return 0.0
        
        if self.view_count is None or self.view_count == 0:
            return 0.0
        
        # Popularity: log10(views) scaled - 100K views = ~0.2, 1M = ~0.3, 10M = 0.35
        log_views = math.log10(max(1, self.view_count))
        popularity = min(0.35, (log_views / 7) * 0.35)
        
        # Engagement: like ratio with diminishing returns
        # 1% likes → 0.1, 3% → 0.2, 5%+ → 0.25
        engagement = 0.0
        if self.like_count and self.view_count > 0:
            like_ratio = self.like_count / self.view_count
            engagement = min(0.25, math.sqrt(like_ratio) * 0.5)
        
        # Recency: exponential decay, halves every 365 days (slower decay)
        # 0 days → 0.25, 365d → 0.125, 730d → 0.0625
        half_life_days = 365
        recency = 0.25 * math.pow(0.5, self.days_old / half_life_days)
        
        # Duration bonus: longer = more valuable (documentaries, courses)
        # <5min → 0, 10min → 0.05, 30min → 0.1, 60min+ → 0.15
        duration_bonus = 0.0
        if self.duration_seconds > 0:
            minutes = self.duration_minutes
            if minutes >= 60:
                duration_bonus = 0.15
            elif minutes >= 30:
                duration_bonus = 0.10
            elif minutes >= 10:
                duration_bonus = 0.05
        
        total = popularity + engagement + recency + duration_bonus
        return round(min(1.0, total), 3)
    
    def extract_keywords(self) -> list[str]:
        """Extract potential topic keywords from title."""
        # Keyword categories
        KEYWORDS = {
            # Programming
            "python", "javascript", "typescript", "rust", "go", "golang", "java", "c++", "c#",
            "ruby", "php", "swift", "kotlin", "scala", "haskell", "elixir", "zig",
            # Frameworks
            "react", "vue", "angular", "svelte", "nextjs", "nuxt", "node", "django", "flask",
            "fastapi", "spring", "rails", "laravel",
            # DevOps/Cloud
            "docker", "kubernetes", "k8s", "aws", "azure", "gcp", "terraform", "ansible",
            "ci/cd", "devops", "github", "gitlab",
            # AI/ML
            "ai", "ml", "machine learning", "deep learning", "neural", "chatgpt", "llm", "gpt",
            "openai", "claude", "gemini", "copilot", "transformer", "diffusion",
            # Editors/Tools
            "linux", "windows", "macos", "vim", "neovim", "vscode", "emacs", "jetbrains",
            "terminal", "shell", "bash", "zsh", "powershell",
            # Content types
            "tutorial", "course", "learn", "beginner", "advanced", "guide", "howto", "explained",
            "review", "unboxing", "comparison", "vs",
            # Media
            "music", "podcast", "interview", "documentary", "news", "analysis",
            # Gaming
            "gaming", "gameplay", "walkthrough", "speedrun", "esports",
            # Health/Fitness
            "health", "fitness", "workout", "diet", "nutrition", "meditation", "yoga",
            # Finance
            "finance", "investing", "crypto", "bitcoin", "stocks", "trading",
            # Politics/Society
            "politics", "society", "economics", "history", "philosophy", "psychology",
        }
        
        title_lower = self.title.lower()
        found = [kw for kw in KEYWORDS if kw in title_lower]
        return found


class Playlist(BaseModel):
    """Represents a YouTube playlist."""
    
    id: str
    title: str
    description: Optional[str] = None
    video_count: Optional[int] = None
