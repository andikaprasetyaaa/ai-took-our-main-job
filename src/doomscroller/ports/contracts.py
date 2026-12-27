"""Protocol interfaces for feed controllers, classifiers, and storage."""
from __future__ import annotations

from typing import Any, Dict, Protocol

from doomscroller.domain.models import (
    InterestProfile,
    SessionMetrics,
    VideoEvent,
    VideoItem,
    ClassificationResult,
)


class FeedPort(Protocol):
    """Controls a short-form video feed surface (Android ADB, simulation, etc.)."""

    source_name: str

    def search(self, query: str) -> bool:
        """Navigate to search results for `query` before scrolling. Returns True if navigated."""

    def read_current_video(self) -> VideoItem:
        """Read metadata and optional frame path for the active video."""

    def dwell(self, seconds: float) -> None:
        """Wait for the requested dwell duration."""

    def like_video(self) -> bool:
        """Perform a Like action. Returns True if executed, False if skipped/dry-run."""

    def save_video(self) -> bool:
        """Perform a Save/Bookmark action. Returns True if executed, False if skipped/dry-run."""

    def next_video(self) -> None:
        """Advance to the next video in the feed."""

    def close(self) -> None:
        """Release any resources cleanly."""


class ClassifierPort(Protocol):
    """Scores a normalized VideoItem against a non-sensitive InterestProfile."""

    name: str

    def classify(self, item: VideoItem, profile: InterestProfile) -> ClassificationResult:
        """Return an explainable classification result in [0.0, 1.0]."""


class StoragePort(Protocol):
    """Persists events, saved video records, and session summaries locally."""

    def record_event(self, event: VideoEvent) -> bool:
        """Persist one VideoEvent. Returns True if saved to the saved-videos log."""

    def save_summary(self, metrics: SessionMetrics) -> None:
        """Persist the final session summary."""

    def get_stats(self) -> Dict[str, Any]:
        """Return a read-only summary snapshot for dashboards/API."""
