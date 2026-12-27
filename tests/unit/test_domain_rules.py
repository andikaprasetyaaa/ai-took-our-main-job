from __future__ import annotations

from doomscroller.domain.models import (
    ActionType,
    ClassificationResult,
    InterestProfile,
    VideoItem,
)
from doomscroller.domain.rules import (
    compute_doom_score,
    decide_action,
    detect_challenge_text,
    extract_hashtags,
    video_fingerprint,
)


def test_extract_hashtags_deduplicates_and_lowercases() -> None:
    tags = extract_hashtags("Look #KBeauty #ootd #kbeauty #Tokyo_2026")
    assert tags == ("#kbeauty", "#ootd", "#tokyo_2026")


def test_detect_challenge_text_catches_english_and_indonesian() -> None:
    assert detect_challenge_text("Please verify you are human to continue") == "verify you are human"
    assert detect_challenge_text("Geser untuk menyelesaikan teka-teki") == "geser untuk menyelesaikan"
    assert detect_challenge_text("Normal coffee vlog #seoul") is None


def test_decide_action_pauses_on_challenge_even_with_high_score() -> None:
    item = VideoItem(source="test", caption="Slide to complete the puzzle")
    res = ClassificationResult(score=0.99, label="match", classifier_name="mock")
    profile = InterestProfile(name="p", like_threshold=0.5, save_threshold=0.8)
    decision = decide_action(item, res, profile)
    assert decision.action == ActionType.PAUSE_MANUAL
    assert decision.challenge_detected is True


def test_decide_action_like_and_save_thresholds() -> None:
    profile = InterestProfile(name="p", like_threshold=0.55, save_threshold=0.80)
    item = VideoItem(source="test", caption="Seoul outfit vlog")

    d_save = decide_action(item, ClassificationResult(0.85, "match", "m"), profile)
    assert d_save.action == ActionType.LIKE_AND_SAVE

    d_like = decide_action(item, ClassificationResult(0.60, "match", "m"), profile)
    assert d_like.action == ActionType.LIKE

    d_skip = decide_action(item, ClassificationResult(0.30, "other", "m"), profile)
    assert d_skip.action == ActionType.SKIP

    d_blocked = decide_action(item, ClassificationResult(0.95, "blocked", "m", blocked=True, reason="spam"), profile)
    assert d_blocked.action == ActionType.SKIP


def test_decide_action_respects_disabled_like_or_save() -> None:
    profile = InterestProfile(name="p", like_threshold=0.5, save_threshold=0.8)
    item = VideoItem(source="test", caption="Fashion")
    res = ClassificationResult(0.90, "match", "m")
    assert decide_action(item, res, profile, enable_like=False, enable_save=True).action == ActionType.SAVE
    assert decide_action(item, res, profile, enable_like=True, enable_save=False).action == ActionType.LIKE


def test_video_fingerprint_prefers_url() -> None:
    v1 = VideoItem(source="a", url="https://www.tiktok.com/@u/video/123", caption="one")
    v2 = VideoItem(source="b", url="https://www.tiktok.com/@u/video/123", caption="two")
    assert video_fingerprint(v1) == video_fingerprint(v2)


def test_compute_doom_score_bounded() -> None:
    assert compute_doom_score(0, 0, 0, 0) == 0.0
    score = compute_doom_score(elapsed_seconds=900, videos_seen=60, skips=45, matches=15)
    assert 0.0 <= score <= 100.0
    assert score > 30.0
