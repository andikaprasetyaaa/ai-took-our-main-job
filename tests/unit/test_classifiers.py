from __future__ import annotations

from doomscroller.adapters.classifiers.composite import CompositeClassifier
from doomscroller.adapters.classifiers.metadata import MetadataKeywordClassifier
from doomscroller.adapters.classifiers.simulation import SimulationClassifier
from doomscroller.domain.models import ClassificationResult, InterestProfile, VideoItem


def test_metadata_classifier_matches_tags_and_keywords() -> None:
    profile = InterestProfile(
        name="style",
        hashtags=("#kbeauty", "#ootd"),
        keywords=("skincare", "lookbook"),
        blocked_keywords=("slot gacor",),
        blocked_creators=("@spam_bot",),
        like_threshold=0.55,
        save_threshold=0.80,
    )
    clf = MetadataKeywordClassifier()

    item_high = VideoItem(
        source="test",
        creator="@creator_a",
        caption="Daily skincare lookbook #kbeauty #ootd",
    )
    res_high = clf.classify(item_high, profile)
    assert res_high.blocked is False
    assert res_high.score >= 0.80
    assert "#kbeauty" in res_high.matched_hashtags
    assert "skincare" in res_high.matched_keywords

    item_blocked = VideoItem(source="test", creator="@ok", caption="Promo slot gacor #kbeauty")
    assert clf.classify(item_blocked, profile).blocked is True

    item_blocked_creator = VideoItem(source="test", creator="spam_bot", caption="#kbeauty")
    assert clf.classify(item_blocked_creator, profile).blocked is True


def test_composite_classifier_blends_visual_and_metadata() -> None:
    profile = InterestProfile(
        name="style",
        hashtags=("#ootd",),
        metadata_weight=0.6,
        visual_weight=0.4,
        like_threshold=0.55,
    )
    meta = MetadataKeywordClassifier()
    vis = SimulationClassifier([
        ClassificationResult(
            score=1.0,
            label="match",
            classifier_name="mock_vis",
            matched_topics=("street fashion outfit lookbook video",),
            reason="mock:1.0",
        )
    ])
    comp = CompositeClassifier(metadata_classifier=meta, visual_classifier=vis)
    item = VideoItem(source="test", caption="check this #ootd", frame_path="dummy.png")
    res = comp.classify(item, profile)
    assert res.classifier_name == "composite"
    assert abs(res.score - (0.55 * 0.6 + 1.0 * 0.4)) < 0.01
    assert res.matched_topics == ("street fashion outfit lookbook video",)
