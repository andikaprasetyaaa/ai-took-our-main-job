"""Core immutable data models for the doom scroller domain."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ActionType(str, Enum):
    LIKE = "LIKE"
    SAVE = "SAVE"
    LIKE_AND_SAVE = "LIKE_AND_SAVE"
    SKIP = "SKIP"
    PAUSE_MANUAL = "PAUSE_MANUAL"


class ChallengeDetectedError(RuntimeError):
    """Raised when a CAPTCHA, verification gate, or login wall is detected."""

    def __init__(self, reason: str, snippet: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.snippet = snippet


@dataclass(frozen=True)
class VideoItem:
    """Normalized representation of a visible short-form video."""

    source: str
    caption: str = ""
    creator: str = ""
    hashtags: Tuple[str, ...] = ()
    url: str = ""
    raw_text: str = ""
    frame_path: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    captured_at: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class InterestProfile:
    """Non-sensitive topic/aesthetic/metadata curation profile."""

    name: str
    description: str = ""
    hashtags: Tuple[str, ...] = ()
    keywords: Tuple[str, ...] = ()
    blocked_keywords: Tuple[str, ...] = ()
    allowed_creators: Tuple[str, ...] = ()
    blocked_creators: Tuple[str, ...] = ()
    positive_visual_prompts: Tuple[str, ...] = ()
    negative_visual_prompts: Tuple[str, ...] = ()
    like_threshold: float = 0.55
    save_threshold: float = 0.80
    metadata_weight: float = 0.70
    visual_weight: float = 0.30
    search_queries: Tuple[str, ...] = ()
    search_boost: float = 0.55


@dataclass(frozen=True)
class ClassificationResult:
    """Score and explainable reasons from a classifier."""

    score: float
    label: str
    classifier_name: str
    blocked: bool = False
    matched_hashtags: Tuple[str, ...] = ()
    matched_keywords: Tuple[str, ...] = ()
    matched_topics: Tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class ActionDecision:
    """Final action chosen by domain rules before rate-limit clamping."""

    action: ActionType
    score: float
    dwell_seconds: float
    reason: str
    challenge_detected: bool = False
    save_metadata: bool = False


@dataclass(frozen=True)
class SafetyLimits:
    """Guardrails enforcing safe, bounded, human-in-the-loop sessions."""

    dry_run: bool = True
    max_videos: int = 30
    max_likes: int = 10
    max_saves: int = 8
    max_actions_per_hour: int = 40
    min_interval_seconds: float = 2.0
    max_interval_seconds: float = 5.0
    matched_dwell_min_seconds: float = 4.0
    matched_dwell_max_seconds: float = 9.0
    skip_dwell_min_seconds: float = 0.8
    skip_dwell_max_seconds: float = 2.2
    enable_like: bool = True
    enable_save: bool = True


@dataclass(frozen=True)
class VideoEvent:
    """Persisted record of one inspected video and outcome."""

    session_id: str
    fingerprint: str
    timestamp: str
    source: str
    profile_name: str
    creator: str
    caption: str
    hashtags: List[str]
    url: str
    classifier_name: str
    score: float
    label: str
    planned_action: str
    executed_action: str
    dry_run: bool
    dwell_seconds: float
    matched_hashtags: List[str]
    matched_keywords: List[str]
    matched_topics: List[str]
    reason: str
    saved_to_disk: bool = False


@dataclass(frozen=True)
class SessionMetrics:
    """Aggregated telemetry and heuristic doom score for a session."""

    session_id: str
    started_at: str
    ended_at: str
    elapsed_seconds: float
    videos_seen: int
    likes_planned: int
    likes_executed: int
    saves_planned: int
    saves_executed: int
    skips: int
    pauses: int
    match_ratio: float
    skip_ratio: float
    scrolls_per_minute: float
    doom_score: float
    dry_run: bool
    stop_reason: str
