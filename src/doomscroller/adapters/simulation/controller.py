"""Simulated short-video feed yielding sample non-sensitive videos."""
from __future__ import annotations

from typing import List, Optional, Sequence

from doomscroller.domain.models import VideoItem
from doomscroller.domain.rules import extract_hashtags


DEFAULT_SAMPLE_VIDEOS: List[VideoItem] = [
    VideoItem(
        source="simulation",
        creator="@tokyo_lookbook",
        caption="Autumn street fashion outfit check in Shibuya #jfashion #ootd #tokyo",
        hashtags=extract_hashtags("#jfashion #ootd #tokyo"),
        url="https://www.tiktok.com/@tokyo_lookbook/video/100001",
    ),
    VideoItem(
        source="simulation",
        creator="@daily_skincare",
        caption="Simple 3-step morning skincare routine and makeup tutorial #kbeauty #skincare",
        hashtags=extract_hashtags("#kbeauty #skincare"),
        url="https://www.tiktok.com/@daily_skincare/video/100002",
    ),
    VideoItem(
        source="simulation",
        creator="@random_clips",
        caption="Funny cat jumping off a sofa #pets #cats",
        hashtags=extract_hashtags("#pets #cats"),
        url="https://www.tiktok.com/@random_clips/video/100003",
    ),
    VideoItem(
        source="simulation",
        creator="@promo_spam",
        caption="Huge giveaway scam click bio for slot gacor bonus",
        hashtags=(),
        url="https://www.tiktok.com/@promo_spam/video/100004",
    ),
    VideoItem(
        source="simulation",
        creator="@seoul_cafes",
        caption="Weekend cafe hopping vlog in Seongsu #seoul #aestheticvlog #travelasia",
        hashtags=extract_hashtags("#seoul #aestheticvlog #travelasia"),
        url="https://www.tiktok.com/@seoul_cafes/video/100005",
    ),
    VideoItem(
        source="simulation",
        creator="@py_builder",
        caption="Building a clean hexagonal python automation CLI #python #coding #ai",
        hashtags=extract_hashtags("#python #coding #ai"),
        url="https://www.tiktok.com/@py_builder/video/100006",
    ),
]


class SimulationFeedAdapter:
    """In-memory FeedPort for testing without an Android device or browser."""

    source_name = "simulation"

    def __init__(self, videos: Optional[Sequence[VideoItem]] = None, dry_run: bool = True) -> None:
        self._videos = list(videos) if videos is not None else list(DEFAULT_SAMPLE_VIDEOS)
        self.dry_run = dry_run
        self._index = 0
        self.likes = 0
        self.saves = 0
        self.swipes = 0
        self.last_search_query: Optional[str] = None
        self.closed = False

    def search(self, query: str) -> bool:
        clean = query.strip()
        if not clean:
            return False
        self.last_search_query = clean
        tokens = [t.lower() for t in clean.split() if t.strip()]
        if tokens:
            matching = [
                v for v in self._videos
                if any(t in f"{v.caption} {' '.join(v.hashtags)} {v.creator}".lower() for t in tokens)
            ]
            if matching:
                rest = [v for v in self._videos if v not in matching]
                self._videos = matching + rest
                self._index = 0
        return True

    def read_current_video(self) -> VideoItem:
        if not self._videos:
            return VideoItem(source=self.source_name, caption="")
        return self._videos[self._index % len(self._videos)]

    def dwell(self, seconds: float) -> None:
        pass

    def like_video(self) -> bool:
        if self.dry_run:
            return False
        self.likes += 1
        return True

    def save_video(self) -> bool:
        if self.dry_run:
            return False
        self.saves += 1
        return True

    def next_video(self) -> None:
        self._index += 1
        self.swipes += 1

    def close(self) -> None:
        self.closed = True
