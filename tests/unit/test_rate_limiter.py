from __future__ import annotations

from doomscroller.application.rate_limiter import RateLimitGuard
from doomscroller.domain.models import SafetyLimits


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_rate_limiter_enforces_session_and_hourly_caps() -> None:
    clock = FakeClock()
    limits = SafetyLimits(max_videos=2, max_likes=2, max_saves=1, max_actions_per_hour=2)
    guard = RateLimitGuard(limits, clock=clock)

    assert guard.can_inspect_more() is True
    guard.record_video_seen()
    guard.record_video_seen()
    assert guard.can_inspect_more() is False

    assert guard.can_like() is True
    guard.record_like()
    assert guard.can_save() is True
    guard.record_save()

    # Hourly cap of 2 reached; save cap also hit.
    assert guard.can_like() is False
    assert guard.can_save() is False

    # After 1 hour, like quota remains (1 < 2), save quota stays hit (1 == 1).
    clock.now += 3601.0
    assert guard.can_like() is True
    assert guard.can_save() is False
