"""Rate limiting, session quotas, and humanized jitter helpers."""
from __future__ import annotations

import random
import time
from collections import deque
from typing import Callable, Deque, Optional

from doomscroller.domain.models import SafetyLimits


class RateLimitGuard:
    """Enforces session video/like/save quotas and sliding-window hourly caps."""

    def __init__(
        self,
        limits: SafetyLimits,
        rng: Optional[random.Random] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limits = limits
        self._rng = rng or random.Random()
        self._clock = clock
        self._action_timestamps: Deque[float] = deque()
        self.videos_seen = 0
        self.likes_executed = 0
        self.saves_executed = 0

    def _prune_hour_window(self, now: float) -> None:
        cutoff = now - 3600.0
        while self._action_timestamps and self._action_timestamps[0] < cutoff:
            self._action_timestamps.popleft()

    def can_inspect_more(self) -> bool:
        return self.videos_seen < self.limits.max_videos

    def record_video_seen(self) -> None:
        self.videos_seen += 1

    def hourly_actions_remaining(self) -> int:
        now = self._clock()
        self._prune_hour_window(now)
        return max(0, self.limits.max_actions_per_hour - len(self._action_timestamps))

    def can_like(self) -> bool:
        return (
            self.limits.enable_like
            and self.likes_executed < self.limits.max_likes
            and self.hourly_actions_remaining() > 0
        )

    def can_save(self) -> bool:
        return (
            self.limits.enable_save
            and self.saves_executed < self.limits.max_saves
            and self.hourly_actions_remaining() > 0
        )

    def record_like(self) -> None:
        self.likes_executed += 1
        self._action_timestamps.append(self._clock())

    def record_save(self) -> None:
        self.saves_executed += 1
        self._action_timestamps.append(self._clock())

    def sample_interval_seconds(self) -> float:
        lo = min(self.limits.min_interval_seconds, self.limits.max_interval_seconds)
        hi = max(self.limits.min_interval_seconds, self.limits.max_interval_seconds)
        return round(self._rng.uniform(max(0.0, lo), max(0.0, hi)), 3)

    def sample_matched_dwell_seconds(self) -> float:
        lo = min(self.limits.matched_dwell_min_seconds, self.limits.matched_dwell_max_seconds)
        hi = max(self.limits.matched_dwell_min_seconds, self.limits.matched_dwell_max_seconds)
        return round(self._rng.uniform(max(0.0, lo), max(0.0, hi)), 3)

    def sample_skip_dwell_seconds(self) -> float:
        lo = min(self.limits.skip_dwell_min_seconds, self.limits.skip_dwell_max_seconds)
        hi = max(self.limits.skip_dwell_min_seconds, self.limits.skip_dwell_max_seconds)
        return round(self._rng.uniform(max(0.0, lo), max(0.0, hi)), 3)
