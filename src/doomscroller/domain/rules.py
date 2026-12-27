"""Pure decision, challenge detection, and doom-score rules."""
from __future__ import annotations

import hashlib
import re
from typing import Optional, Tuple

from .models import (
    ActionDecision,
    ActionType,
    ClassificationResult,
    InterestProfile,
    VideoItem,
)

_HASHTAG_RE = re.compile(r"(?<!\w)#([A-Za-z0-9_\u00C0-\u024F\u3040-\u30FF\u4E00-\u9FFF]+)")

CHALLENGE_PATTERNS: Tuple[str, ...] = (
    "verify you are human",
    "verify to continue",
    "slide to complete",
    "drag the puzzle",
    "complete the puzzle",
    "captcha",
    "security check",
    "unusual activity",
    "too many attempts",
    "log in to continue",
    "login to continue",
    "sign in to continue",
    "verifikasi bahwa anda manusia",
    "verifikasi untuk melanjutkan",
    "geser untuk menyelesaikan",
    "selesaikan teka-teki",
    "pemeriksaan keamanan",
    "aktivitas tidak biasa",
    "terlalu banyak percobaan",
    "masuk untuk melanjutkan",
)


def extract_hashtags(text: str) -> Tuple[str, ...]:
    """Extract normalized lowercase hashtags prefixed with '#'."""
    if not text:
        return ()
    seen = []
    seen_set = set()
    for match in _HASHTAG_RE.findall(text):
        tag = f"#{match.lower()}"
        if tag not in seen_set:
            seen_set.add(tag)
            seen.append(tag)
    return tuple(seen)


def detect_challenge_text(text: str) -> Optional[str]:
    """Return the matched challenge indicator if a CAPTCHA/login gate appears."""
    if not text:
        return None
    normalized = " ".join(text.lower().split())
    for phrase in CHALLENGE_PATTERNS:
        if phrase in normalized:
            return phrase
    return None


def video_fingerprint(item: VideoItem) -> str:
    """Create a deterministic deduplication key for a video item."""
    if item.url:
        basis = f"url:{item.url.strip().lower()}"
    else:
        creator = item.creator.strip().lower()
        caption = " ".join(item.caption.strip().lower().split())
        basis = f"meta:{item.source}|{creator}|{caption[:240]}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:20]


def clamp_score(score: float) -> float:
    return max(0.0, min(1.0, float(score)))


def decide_action(
    item: VideoItem,
    result: ClassificationResult,
    profile: InterestProfile,
    enable_like: bool = True,
    enable_save: bool = True,
    matched_dwell_seconds: float = 6.0,
    skip_dwell_seconds: float = 1.2,
) -> ActionDecision:
    """Map a video and classification result to an explainable domain action."""
    challenge = detect_challenge_text(f"{item.caption} {item.raw_text}")
    if challenge:
        return ActionDecision(
            action=ActionType.PAUSE_MANUAL,
            score=0.0,
            dwell_seconds=0.0,
            reason=f"challenge_detected:{challenge}",
            challenge_detected=True,
            save_metadata=False,
        )

    score = clamp_score(result.score)
    if result.blocked:
        return ActionDecision(
            action=ActionType.SKIP,
            score=score,
            dwell_seconds=max(0.0, skip_dwell_seconds),
            reason=result.reason or "blocked_by_profile",
            save_metadata=False,
        )

    should_save = enable_save and score >= profile.save_threshold
    should_like = enable_like and score >= profile.like_threshold

    if should_like and should_save:
        return ActionDecision(
            action=ActionType.LIKE_AND_SAVE,
            score=score,
            dwell_seconds=max(0.0, matched_dwell_seconds),
            reason=result.reason or "score_above_save_threshold",
            save_metadata=True,
        )
    if should_save:
        return ActionDecision(
            action=ActionType.SAVE,
            score=score,
            dwell_seconds=max(0.0, matched_dwell_seconds),
            reason=result.reason or "score_above_save_threshold",
            save_metadata=True,
        )
    if should_like:
        return ActionDecision(
            action=ActionType.LIKE,
            score=score,
            dwell_seconds=max(0.0, matched_dwell_seconds),
            reason=result.reason or "score_above_like_threshold",
            save_metadata=True,
        )

    return ActionDecision(
        action=ActionType.SKIP,
        score=score,
        dwell_seconds=max(0.0, skip_dwell_seconds),
        reason=result.reason or "score_below_threshold",
        save_metadata=False,
    )


def compute_doom_score(
    elapsed_seconds: float,
    videos_seen: int,
    skips: int,
    matches: int,
) -> float:
    """Compute a transparent heuristic doom-scrolling index in [0, 100].

    Higher scores correspond to longer sessions, rapid scrolling, and high skip
    churn (classic mindless scrolling signals).
    """
    if videos_seen <= 0:
        return 0.0
    minutes = max(elapsed_seconds / 60.0, 1.0 / 60.0)
    scrolls_per_min = videos_seen / minutes
    skip_ratio = max(0.0, min(1.0, skips / videos_seen))
    match_ratio = max(0.0, min(1.0, matches / videos_seen))

    velocity_component = min(40.0, scrolls_per_min * 2.5)
    duration_component = min(30.0, (elapsed_seconds / 1800.0) * 30.0)
    churn_component = skip_ratio * 25.0
    low_curation_bonus = (1.0 - match_ratio) * 5.0
    return round(min(100.0, velocity_component + duration_component + churn_component + low_curation_bonus), 2)
