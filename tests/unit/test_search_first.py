from __future__ import annotations

import random
from pathlib import Path
from typing import List, Sequence, Tuple

import pytest

from doomscroller.adapters.android_adb.controller import (
    AndroidAdbFeedAdapter,
    sanitize_search_query,
)
from doomscroller.adapters.android_adb.ui_parser import parse_ui_dump
from doomscroller.adapters.classifiers.metadata import MetadataKeywordClassifier
from doomscroller.adapters.simulation.controller import SimulationFeedAdapter
from doomscroller.adapters.storage.local_store import JsonlEventStore
from doomscroller.application.service import ScrollLoopService
from doomscroller.domain.models import InterestProfile, SafetyLimits, VideoItem

SEARCH_HOME_XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node index="0" text="" resource-id="" bounds="[0,0][1080,2400]">
    <node index="1" text="" resource-id="com.zhiliaoapp.musically:id/search_btn" content-desc="Search" bounds="[940,120][1040,220]" />
  </node>
</hierarchy>"""

SEARCH_RESULTS_XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node index="0" text="" resource-id="" bounds="[0,0][1080,2400]">
    <node index="1" text="Videos" resource-id="com.zhiliaoapp.musically:id/tab_videos" bounds="[220,240][380,320]" />
  </node>
</hierarchy>"""

SEARCH_VIDEOS_GRID_XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node index="0" text="" resource-id="" bounds="[0,0][1080,2400]">
    <node index="1" text="" resource-id="com.zhiliaoapp.musically:id/video_cover" clickable="true" bounds="[20,380][520,1080]" />
    <node index="2" text="" resource-id="com.zhiliaoapp.musically:id/video_cover" clickable="true" bounds="[560,380][1060,1080]" />
  </node>
</hierarchy>"""

PLAYER_OPEN_XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node index="0" text="" resource-id="" bounds="[0,0][1080,2400]">
    <node index="1" text="@demo" resource-id="com.zhiliaoapp.musically:id/author_name" bounds="[36,1840][380,1900]" />
    <node index="2" text="" resource-id="com.zhiliaoapp.musically:id/digg_btn" content-desc="Like video" bounds="[940,1300][1044,1404]" />
  </node>
</hierarchy>"""


class SearchMockAdbRunner:
    def __init__(self, xml_sequence: Sequence[str] = ()) -> None:
        self.commands: List[Tuple[str, ...]] = []
        self._xml_sequence = list(xml_sequence) if xml_sequence else [
            SEARCH_HOME_XML,
            SEARCH_RESULTS_XML,
            SEARCH_VIDEOS_GRID_XML,
            PLAYER_OPEN_XML,
        ]
        self._dump_count = 0

    def run_text(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, str, str]:
        self.commands.append(tuple(args))
        cmd = " ".join(args)
        if cmd.endswith("devices"):
            return 0, "List of devices attached\nemulator-5554\tdevice\n", ""
        if "wm size" in cmd:
            return 0, "Physical size: 1080x2400\n", ""
        if "dumpsys activity activities" in cmd:
            return 0, "topResumedActivity: ActivityRecord{abc com.zhiliaoapp.musically/.Splash}\n", ""
        if "uiautomator dump" in cmd:
            return 0, "UI hierchary dumped\n", ""
        if "cat /sdcard/doomscroller_ui.xml" in cmd:
            idx = min(self._dump_count, len(self._xml_sequence) - 1)
            self._dump_count += 1
            return 0, self._xml_sequence[idx], ""
        if "input tap" in cmd or "input text" in cmd or "input keyevent" in cmd or "input swipe" in cmd:
            return 0, "", ""
        return 1, "", f"unexpected: {cmd}"

    def run_bytes(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, bytes, str]:
        return 0, b"", ""


def test_sanitize_search_query_allows_safe_text_and_blocks_shell_chars() -> None:
    assert sanitize_search_query("  kfashion   lookbook #ootd ") == "kfashion lookbook #ootd"
    for bad in ("", "hello; rm -rf /", "abc && whoami", "$(id)", "test'quote", "a|b"):
        with pytest.raises(ValueError):
            sanitize_search_query(bad)


def test_ui_parser_finds_search_videos_tab_and_first_card() -> None:
    home = parse_ui_dump(SEARCH_HOME_XML)
    assert home.search_bounds is not None and home.search_bounds.center() == (990, 170)
    results = parse_ui_dump(SEARCH_RESULTS_XML)
    assert results.videos_tab_bounds is not None and results.videos_tab_bounds.center() == (300, 280)
    grid = parse_ui_dump(SEARCH_VIDEOS_GRID_XML)
    assert grid.first_video_bounds is not None and grid.first_video_bounds.center() == (270, 730)


def test_adb_search_taps_search_types_encoded_query_and_opens_first_video() -> None:
    runner = SearchMockAdbRunner()
    adapter = AndroidAdbFeedAdapter(dry_run=True, runner=runner, rng=random.Random(2), sleeper=lambda _: None)
    assert adapter.search("kfashion lookbook") is True

    text_cmds = [c for c in runner.commands if "text" in c]
    enter_cmds = [c for c in runner.commands if "66" in c]
    taps = [c for c in runner.commands if "tap" in c]
    assert text_cmds and text_cmds[0][-1] == "kfashion%slookbook"
    assert len(enter_cmds) == 1
    assert len(taps) == 3  # search button -> Videos tab -> first video cover card
    cx, cy = int(taps[2][-2]), int(taps[2][-1])
    assert 20 <= cx <= 520 and 380 <= cy <= 1080


def test_adb_search_retries_lower_grid_tap_if_player_not_open() -> None:
    runner = SearchMockAdbRunner([
        SEARCH_HOME_XML,
        SEARCH_RESULTS_XML,
        SEARCH_VIDEOS_GRID_XML,
        SEARCH_VIDEOS_GRID_XML,  # still on grid after first tap
    ])
    adapter = AndroidAdbFeedAdapter(dry_run=True, runner=runner, rng=random.Random(2), sleeper=lambda _: None)
    assert adapter.search("kfashion lookbook") is True
    taps = [c for c in runner.commands if "tap" in c]
    assert len(taps) == 4  # search -> Videos tab -> first card -> retry lower grid


def test_search_boost_matches_minimal_caption_while_still_blocking_spam() -> None:
    profile = InterestProfile(
        name="p",
        hashtags=("#kbeauty",),
        blocked_keywords=("slot gacor",),
        like_threshold=0.55,
        save_threshold=0.80,
        search_boost=0.55,
    )
    clf = MetadataKeywordClassifier()

    minimal = VideoItem(source="adb", caption="✨", metadata={"search_query": "dance cover"})
    res_min = clf.classify(minimal, profile)
    assert res_min.score == 0.55
    assert res_min.label == "match"
    assert "search_seed:dance cover" in res_min.reason

    spam = VideoItem(source="adb", caption="slot gacor jackpot", metadata={"search_query": "dance cover"})
    res_spam = clf.classify(spam, profile)
    assert res_spam.blocked is True
    assert res_spam.score == 0.0


def test_scroll_service_calls_search_before_scrolling(tmp_path: Path) -> None:
    videos = [
        VideoItem(source="simulation", creator="@a", caption="plain clip"),
        VideoItem(source="simulation", creator="@b", caption="tokyo street fashion #tokyo"),
    ]
    feed = SimulationFeedAdapter(videos=videos, dry_run=False)
    profile = InterestProfile(name="p", hashtags=("#tokyo",), like_threshold=0.55, save_threshold=0.80, search_boost=0.55)
    store = JsonlEventStore(tmp_path)
    limits = SafetyLimits(dry_run=False, max_videos=2, min_interval_seconds=0, max_interval_seconds=0, matched_dwell_min_seconds=0, matched_dwell_max_seconds=0, skip_dwell_min_seconds=0, skip_dwell_max_seconds=0)

    summary = ScrollLoopService(
        feed,
        MetadataKeywordClassifier(),
        store,
        profile,
        limits,
        sleeper=lambda _: None,
        search_query="tokyo fashion",
    ).run()
    assert feed.last_search_query == "tokyo fashion"
    assert summary.videos_seen == 2
    assert summary.likes_executed == 2  # both came from search seed
    assert summary.saves_executed == 1  # only #tokyo crossed save threshold 0.80
