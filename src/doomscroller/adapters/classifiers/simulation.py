"""Deterministic classifier for offline testing and demos."""
from __future__ import annotations

from typing import Optional, Sequence

from doomscroller.domain.models import ClassificationResult, InterestProfile, VideoItem


class SimulationClassifier:
    """Cycles through canned results to verify pipeline wiring cleanly."""

    name = "simulation"

    def __init__(self, results: Optional[Sequence[ClassificationResult]] = None) -> None:
        self._results = list(results) if results else [
            ClassificationResult(score=0.90, label="match", classifier_name=self.name, matched_hashtags=("#kbeauty",), reason="sim:high_match"),
            ClassificationResult(score=0.65, label="match", classifier_name=self.name, matched_keywords=("outfit",), reason="sim:like_match"),
            ClassificationResult(score=0.20, label="other", classifier_name=self.name, reason="sim:skip"),
        ]
        self._index = 0

    def classify(self, item: VideoItem, profile: InterestProfile) -> ClassificationResult:
        res = self._results[self._index % len(self._results)]
        self._index += 1
        return res
