"""Fast zero-dependency hashtag, keyword, and creator metadata classifier."""
from __future__ import annotations

import re
from typing import List, Tuple

from doomscroller.domain.models import ClassificationResult, InterestProfile, VideoItem
from doomscroller.domain.rules import extract_hashtags


def _normalize_tag(tag: str) -> str:
    clean = tag.strip().lower()
    if not clean:
        return ""
    return clean if clean.startswith("#") else f"#{clean}"


def _normalize_handle(handle: str) -> str:
    return handle.strip().lower().lstrip("@")


def _contains_phrase(haystack: str, phrase: str) -> bool:
    clean = phrase.strip().lower()
    if not clean:
        return False
    pattern = rf"(?<!\w){re.escape(clean)}(?!\w)"
    return re.search(pattern, haystack) is not None


class MetadataKeywordClassifier:
    """Scores videos strictly from caption text, hashtags, and creator lists."""

    name = "metadata_keyword"

    def classify(self, item: VideoItem, profile: InterestProfile) -> ClassificationResult:
        creator = _normalize_handle(item.creator)
        combined_text = " ".join(part for part in (item.caption, item.raw_text) if part).lower()

        item_tags = set(_normalize_tag(t) for t in item.hashtags if _normalize_tag(t))
        item_tags.update(extract_hashtags(combined_text))

        blocked_creators = {_normalize_handle(c) for c in profile.blocked_creators if _normalize_handle(c)}
        if creator and creator in blocked_creators:
            return ClassificationResult(
                score=0.0,
                label="blocked",
                classifier_name=self.name,
                blocked=True,
                reason=f"blocked_creator:@{creator}",
            )

        for bad_kw in profile.blocked_keywords:
            if _contains_phrase(combined_text, bad_kw):
                return ClassificationResult(
                    score=0.0,
                    label="blocked",
                    classifier_name=self.name,
                    blocked=True,
                    reason=f"blocked_keyword:{bad_kw.strip().lower()}",
                )

        allowed_creators = {_normalize_handle(c) for c in profile.allowed_creators if _normalize_handle(c)}
        creator_match = bool(creator and creator in allowed_creators)

        target_tags = [_normalize_tag(t) for t in profile.hashtags if _normalize_tag(t)]
        matched_tags: List[str] = [t for t in target_tags if t in item_tags]

        matched_keywords: List[str] = []
        for kw in profile.keywords:
            norm_kw = kw.strip().lower()
            if norm_kw and _contains_phrase(combined_text, norm_kw):
                matched_keywords.append(norm_kw)

        # Weighted evidence score tuned so 1 hashtag/keyword crosses typical like_threshold
        # while multiple corroborating signals push into save_threshold.
        score = 0.0
        search_query = str(item.metadata.get("search_query", "")).strip()
        if search_query and profile.search_boost > 0.0:
            score += max(0.0, min(1.0, profile.search_boost))
        if creator_match:
            score += 0.65
        if matched_tags:
            score += min(0.85, 0.55 + 0.15 * (len(matched_tags) - 1))
        if matched_keywords:
            score += min(0.75, 0.35 + 0.18 * (len(matched_keywords) - 1))
        score = min(1.0, score)

        reasons: List[str] = []
        if search_query and profile.search_boost > 0.0:
            reasons.append(f"search_seed:{search_query}")
        if creator_match:
            reasons.append(f"creator:@{creator}")
        if matched_tags:
            reasons.append(f"tags:{','.join(matched_tags[:5])}")
        if matched_keywords:
            reasons.append(f"keywords:{','.join(matched_keywords[:5])}")

        label = "match" if score >= profile.like_threshold else "other"
        return ClassificationResult(
            score=round(score, 4),
            label=label,
            classifier_name=self.name,
            blocked=False,
            matched_hashtags=tuple(matched_tags),
            matched_keywords=tuple(matched_keywords),
            reason=";".join(reasons) if reasons else "no_metadata_match",
        )
