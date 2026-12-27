"""Session telemetry tracking and summary generation."""
from __future__ import annotations

import time
import uuid
from typing import Callable, Optional

from doomscroller.domain.models import ActionType, SessionMetrics, utc_now_iso
from doomscroller.domain.rules import compute_doom_score


class SessionTracker:
    """Tracks counts, elapsed time, and doom score across a single run."""

    def __init__(
        self,
        dry_run: bool,
        session_id: Optional[str] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.session_id = session_id or uuid.uuid4().hex[:12]
        self.dry_run = dry_run
        self.started_at = utc_now_iso()
        self._clock = clock
        self._start_mono = clock()
        self.videos_seen = 0
        self.likes_planned = 0
        self.likes_executed = 0
        self.saves_planned = 0
        self.saves_executed = 0
        self.skips = 0
        self.pauses = 0
        self.matches = 0

    def record(
        self,
        planned_action: ActionType,
        liked_live: bool,
        saved_live: bool,
    ) -> None:
        self.videos_seen += 1
        if planned_action in (ActionType.LIKE, ActionType.LIKE_AND_SAVE):
            self.likes_planned += 1
        if planned_action in (ActionType.SAVE, ActionType.LIKE_AND_SAVE):
            self.saves_planned += 1
        if planned_action in (ActionType.LIKE, ActionType.SAVE, ActionType.LIKE_AND_SAVE):
            self.matches += 1
        elif planned_action == ActionType.SKIP:
            self.skips += 1
        elif planned_action == ActionType.PAUSE_MANUAL:
            self.pauses += 1

        if liked_live:
            self.likes_executed += 1
        if saved_live:
            self.saves_executed += 1

    def build_summary(self, stop_reason: str = "completed") -> SessionMetrics:
        elapsed = max(0.0, self._clock() - self._start_mono)
        minutes = max(elapsed / 60.0, 1.0 / 60.0)
        match_ratio = (self.matches / self.videos_seen) if self.videos_seen else 0.0
        skip_ratio = (self.skips / self.videos_seen) if self.videos_seen else 0.0
        return SessionMetrics(
            session_id=self.session_id,
            started_at=self.started_at,
            ended_at=utc_now_iso(),
            elapsed_seconds=round(elapsed, 3),
            videos_seen=self.videos_seen,
            likes_planned=self.likes_planned,
            likes_executed=self.likes_executed,
            saves_planned=self.saves_planned,
            saves_executed=self.saves_executed,
            skips=self.skips,
            pauses=self.pauses,
            match_ratio=round(match_ratio, 4),
            skip_ratio=round(skip_ratio, 4),
            scrolls_per_minute=round(self.videos_seen / minutes, 2),
            doom_score=compute_doom_score(elapsed, self.videos_seen, self.skips, self.matches),
            dry_run=self.dry_run,
            stop_reason=stop_reason,
        )
