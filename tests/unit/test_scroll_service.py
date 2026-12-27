from __future__ import annotations

from pathlib import Path

from doomscroller.adapters.classifiers.metadata import MetadataKeywordClassifier
from doomscroller.adapters.simulation.controller import SimulationFeedAdapter
from doomscroller.adapters.storage.local_store import JsonlEventStore
from doomscroller.application.service import ScrollLoopService
from doomscroller.domain.models import InterestProfile, SafetyLimits, VideoItem


def test_scroll_service_dry_run_vs_live(tmp_path: Path) -> None:
    videos = [
        VideoItem(source="simulation", creator="@a", caption="outfit #kbeauty #ootd", hashtags=("#kbeauty", "#ootd")),
        VideoItem(source="simulation", creator="@b", caption="unrelated clip #cats", hashtags=("#cats",)),
    ]
    profile = InterestProfile(
        name="p",
        hashtags=("#kbeauty", "#ootd"),
        keywords=("outfit",),
        like_threshold=0.55,
        save_threshold=0.80,
    )

    feed_dry = SimulationFeedAdapter(videos=videos, dry_run=True)
    store_dry = JsonlEventStore(tmp_path / "dry")
    limits_dry = SafetyLimits(dry_run=True, max_videos=2, min_interval_seconds=0, max_interval_seconds=0, matched_dwell_min_seconds=0, matched_dwell_max_seconds=0, skip_dwell_min_seconds=0, skip_dwell_max_seconds=0)
    summary_dry = ScrollLoopService(feed_dry, MetadataKeywordClassifier(), store_dry, profile, limits_dry, sleeper=lambda _: None).run()
    assert summary_dry.videos_seen == 2
    assert summary_dry.likes_planned == 1
    assert summary_dry.likes_executed == 0
    assert feed_dry.likes == 0
    assert feed_dry.closed is True

    feed_live = SimulationFeedAdapter(videos=videos, dry_run=False)
    store_live = JsonlEventStore(tmp_path / "live")
    limits_live = SafetyLimits(dry_run=False, max_videos=2, min_interval_seconds=0, max_interval_seconds=0, matched_dwell_min_seconds=0, matched_dwell_max_seconds=0, skip_dwell_min_seconds=0, skip_dwell_max_seconds=0)
    summary_live = ScrollLoopService(feed_live, MetadataKeywordClassifier(), store_live, profile, limits_live, sleeper=lambda _: None).run()
    assert summary_live.likes_executed == 1
    assert summary_live.saves_executed == 1
    assert feed_live.likes == 1
    assert feed_live.saves == 1


def test_scroll_service_halts_immediately_on_challenge(tmp_path: Path) -> None:
    videos = [
        VideoItem(source="simulation", creator="@x", caption="Verify you are human"),
        VideoItem(source="simulation", creator="@y", caption="#kbeauty"),
    ]
    profile = InterestProfile(name="p", hashtags=("#kbeauty",))
    feed = SimulationFeedAdapter(videos=videos, dry_run=False)
    store = JsonlEventStore(tmp_path / "cap")
    limits = SafetyLimits(dry_run=False, max_videos=5, min_interval_seconds=0, max_interval_seconds=0, matched_dwell_min_seconds=0, matched_dwell_max_seconds=0, skip_dwell_min_seconds=0, skip_dwell_max_seconds=0)
    summary = ScrollLoopService(feed, MetadataKeywordClassifier(), store, profile, limits, sleeper=lambda _: None).run()
    assert summary.videos_seen == 1
    assert summary.pauses == 1
    assert feed.swipes == 0
    assert "challenge_pause" in summary.stop_reason
