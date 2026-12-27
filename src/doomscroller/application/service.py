"""Core orchestration loop binding feed, classifier, rules, limits, and storage."""
from __future__ import annotations

import logging
import time
from typing import Callable, Optional

from doomscroller.domain.models import (
    ActionType,
    ChallengeDetectedError,
    InterestProfile,
    SafetyLimits,
    SessionMetrics,
    VideoEvent,
    VideoItem,
    utc_now_iso,
)
from doomscroller.domain.rules import decide_action, video_fingerprint
from doomscroller.ports.contracts import ClassifierPort, FeedPort, StoragePort

from .rate_limiter import RateLimitGuard
from .session_tracker import SessionTracker

logger = logging.getLogger(__name__)


class ScrollLoopService:
    """Runs a bounded, guarded curation session across any FeedPort."""

    def __init__(
        self,
        feed: FeedPort,
        classifier: ClassifierPort,
        storage: StoragePort,
        profile: InterestProfile,
        limits: SafetyLimits,
        guard: Optional[RateLimitGuard] = None,
        sleeper: Callable[[float], None] = time.sleep,
        on_event: Optional[Callable[[VideoEvent], None]] = None,
        search_query: Optional[str] = None,
    ) -> None:
        self.feed = feed
        self.classifier = classifier
        self.storage = storage
        self.profile = profile
        self.limits = limits
        self.guard = guard or RateLimitGuard(limits)
        self.sleeper = sleeper
        self.on_event = on_event
        self.search_query = (search_query or "").strip() or None
        self.tracker = SessionTracker(dry_run=limits.dry_run)

    def _execute_decision_name(self, liked: bool, saved: bool, paused: bool) -> str:
        if paused:
            return ActionType.PAUSE_MANUAL.value
        if liked and saved:
            return ActionType.LIKE_AND_SAVE.value
        if liked:
            return ActionType.LIKE.value
        if saved:
            return ActionType.SAVE.value
        return "DRY_RUN_MATCH" if self.limits.dry_run else ActionType.SKIP.value

    def _record_challenge_pause(self, reason_text: str) -> None:
        self.tracker.record(ActionType.PAUSE_MANUAL, False, False)
        event = VideoEvent(
            session_id=self.tracker.session_id,
            fingerprint=f"challenge:{int(time.time())}",
            timestamp=utc_now_iso(),
            source=self.feed.source_name,
            profile_name=self.profile.name,
            creator="",
            caption="",
            hashtags=[],
            url="",
            classifier_name=self.classifier.name,
            score=0.0,
            label="challenge",
            planned_action=ActionType.PAUSE_MANUAL.value,
            executed_action=ActionType.PAUSE_MANUAL.value,
            dry_run=self.limits.dry_run,
            dwell_seconds=0.0,
            matched_hashtags=[],
            matched_keywords=[],
            matched_topics=[],
            reason=f"challenge_detected:{reason_text}",
            saved_to_disk=False,
        )
        self.storage.record_event(event)
        if self.on_event:
            self.on_event(event)
        logger.warning("Paused for manual intervention: %s", reason_text)

    def run(self) -> SessionMetrics:
        stop_reason = "max_videos_reached"
        try:
            if self.search_query:
                try:
                    logger.info("Running search-first seed query: %s", self.search_query)
                    self.feed.search(self.search_query)
                except ChallengeDetectedError as exc:
                    self._record_challenge_pause(exc.reason)
                    stop_reason = f"challenge_pause:{exc.reason}"
                    return self.tracker.build_summary(stop_reason=stop_reason)

            while self.guard.can_inspect_more():
                try:
                    item = self.feed.read_current_video()
                except ChallengeDetectedError as exc:
                    self._record_challenge_pause(exc.reason)
                    stop_reason = f"challenge_pause:{exc.reason}"
                    break

                if self.search_query and "search_query" not in item.metadata:
                    item = VideoItem(
                        source=item.source,
                        caption=item.caption,
                        creator=item.creator,
                        hashtags=item.hashtags,
                        url=item.url,
                        raw_text=item.raw_text,
                        frame_path=item.frame_path,
                        metadata={**item.metadata, "search_query": self.search_query},
                        captured_at=item.captured_at,
                    )

                self.guard.record_video_seen()
                result = self.classifier.classify(item, self.profile)
                decision = decide_action(
                    item=item,
                    result=result,
                    profile=self.profile,
                    enable_like=self.limits.enable_like,
                    enable_save=self.limits.enable_save,
                    matched_dwell_seconds=self.guard.sample_matched_dwell_seconds(),
                    skip_dwell_seconds=self.guard.sample_skip_dwell_seconds(),
                )

                liked_live = False
                saved_live = False
                paused = decision.action == ActionType.PAUSE_MANUAL
                reason = decision.reason

                if paused:
                    self.tracker.record(ActionType.PAUSE_MANUAL, False, False)
                    executed = ActionType.PAUSE_MANUAL.value
                    stop_reason = f"challenge_pause:{decision.reason}"
                else:
                    if decision.dwell_seconds > 0:
                        self.feed.dwell(decision.dwell_seconds)

                    wants_like = decision.action in (ActionType.LIKE, ActionType.LIKE_AND_SAVE)
                    wants_save = decision.action in (ActionType.SAVE, ActionType.LIKE_AND_SAVE)

                    if wants_like:
                        if not self.limits.dry_run and self.guard.can_like():
                            liked_live = self.feed.like_video()
                            if liked_live:
                                self.guard.record_like()
                        elif not self.limits.dry_run and not self.guard.can_like():
                            reason = f"{reason};like_quota_reached"

                    if wants_save:
                        if not self.limits.dry_run and self.guard.can_save():
                            saved_live = self.feed.save_video()
                            if saved_live:
                                self.guard.record_save()
                        elif not self.limits.dry_run and not self.guard.can_save():
                            reason = f"{reason};save_quota_reached"

                    if decision.action == ActionType.SKIP:
                        executed = ActionType.SKIP.value
                    else:
                        executed = self._execute_decision_name(liked_live, saved_live, False)
                        if not self.limits.dry_run and not liked_live and not saved_live:
                            executed = "QUOTA_OR_UNAVAILABLE"

                    self.tracker.record(decision.action, liked_live, saved_live)

                event = VideoEvent(
                    session_id=self.tracker.session_id,
                    fingerprint=video_fingerprint(item),
                    timestamp=utc_now_iso(),
                    source=item.source or self.feed.source_name,
                    profile_name=self.profile.name,
                    creator=item.creator,
                    caption=item.caption,
                    hashtags=list(item.hashtags),
                    url=item.url,
                    classifier_name=result.classifier_name,
                    score=round(decision.score, 4),
                    label=result.label,
                    planned_action=decision.action.value,
                    executed_action=executed,
                    dry_run=self.limits.dry_run,
                    dwell_seconds=decision.dwell_seconds,
                    matched_hashtags=list(result.matched_hashtags),
                    matched_keywords=list(result.matched_keywords),
                    matched_topics=list(result.matched_topics),
                    reason=reason,
                    saved_to_disk=False,
                )
                saved_to_disk = self.storage.record_event(event)
                if saved_to_disk:
                    event = VideoEvent(**{**event.__dict__, "saved_to_disk": True})
                if self.on_event:
                    self.on_event(event)

                if paused:
                    logger.warning("Paused for manual intervention: %s", decision.reason)
                    break

                if self.guard.can_inspect_more():
                    self.feed.next_video()
                    interval = self.guard.sample_interval_seconds()
                    if interval > 0:
                        self.sleeper(interval)
        except KeyboardInterrupt:
            stop_reason = "interrupted_by_user"
        finally:
            summary = self.tracker.build_summary(stop_reason=stop_reason)
            self.storage.save_summary(summary)
            self.feed.close()

        return summary
