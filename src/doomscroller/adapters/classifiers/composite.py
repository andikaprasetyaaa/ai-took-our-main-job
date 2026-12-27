"""Weighted composite classifier combining metadata and optional visual signals."""
from __future__ import annotations

from typing import List, Optional, Tuple

from doomscroller.domain.models import ClassificationResult, InterestProfile, VideoItem
from doomscroller.ports.contracts import ClassifierPort


class CompositeClassifier:
    """Blends metadata scoring with an optional visual topic classifier."""

    name = "composite"

    def __init__(
        self,
        metadata_classifier: ClassifierPort,
        visual_classifier: Optional[ClassifierPort] = None,
    ) -> None:
        self.metadata_classifier = metadata_classifier
        self.visual_classifier = visual_classifier

    def classify(self, item: VideoItem, profile: InterestProfile) -> ClassificationResult:
        meta_res = self.metadata_classifier.classify(item, profile)
        if meta_res.blocked:
            return meta_res

        if self.visual_classifier is None or not item.frame_path:
            return meta_res

        vis_res = self.visual_classifier.classify(item, profile)
        if vis_res.label == "skipped":
            return meta_res

        w_meta = max(0.0, profile.metadata_weight)
        w_vis = max(0.0, profile.visual_weight)
        total_w = w_meta + w_vis
        if total_w <= 0.0:
            score = meta_res.score
        else:
            score = (meta_res.score * w_meta + vis_res.score * w_vis) / total_w

        score = round(max(0.0, min(1.0, score)), 4)
        reasons: List[str] = [meta_res.reason, vis_res.reason]
        matched_topics: Tuple[str, ...] = vis_res.matched_topics
        label = "match" if score >= profile.like_threshold else "other"

        return ClassificationResult(
            score=score,
            label=label,
            classifier_name=self.name,
            blocked=False,
            matched_hashtags=meta_res.matched_hashtags,
            matched_keywords=meta_res.matched_keywords,
            matched_topics=matched_topics,
            reason="|".join(r for r in reasons if r),
        )
