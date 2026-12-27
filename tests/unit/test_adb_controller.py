from __future__ import annotations

import random
from pathlib import Path
from typing import List, Sequence, Tuple

import pytest

from doomscroller.adapters.android_adb.controller import AndroidAdbFeedAdapter, validate_serial
from doomscroller.domain.models import ChallengeDetectedError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class MockAdbRunner:
    def __init__(self, xml_payload: str, foreground_pkg: str = "com.zhiliaoapp.musically") -> None:
        self.xml_payload = xml_payload
        self.foreground_pkg = foreground_pkg
        self.commands: List[Tuple[str, ...]] = []

    def run_text(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, str, str]:
        self.commands.append(tuple(args))
        cmd = " ".join(args)
        if cmd.endswith("devices"):
            return 0, "List of devices attached\nemulator-5554\tdevice\n", ""
        if "wm size" in cmd:
            return 0, "Physical size: 1080x2400\n", ""
        if "dumpsys activity activities" in cmd:
            return 0, f"topResumedActivity: ActivityRecord{{abc {self.foreground_pkg}/.Splash}}\n", ""
        if "uiautomator dump" in cmd:
            return 0, "UI hierchary dumped to: /sdcard/doomscroller_ui.xml\n", ""
        if "cat /sdcard/doomscroller_ui.xml" in cmd:
            return 0, self.xml_payload, ""
        if "input tap" in cmd or "input swipe" in cmd:
            return 0, "", ""
        return 1, "", f"unexpected command: {cmd}"

    def run_bytes(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, bytes, str]:
        self.commands.append(tuple(args))
        return 0, b"\x89PNG\r\n\x1a\nfake", ""


def test_validate_serial_rejects_shell_chars() -> None:
    assert validate_serial("emulator-5554") == "emulator-5554"
    assert validate_serial("192.168.1.5:5555") == "192.168.1.5:5555"
    with pytest.raises(ValueError):
        validate_serial("abc; rm -rf /")


def test_adb_controller_dry_run_never_taps_like_or_save() -> None:
    xml_text = (FIXTURES / "sample_feed_ui.xml").read_text(encoding="utf-8")
    runner = MockAdbRunner(xml_text)
    adapter = AndroidAdbFeedAdapter(dry_run=True, runner=runner, rng=random.Random(1), sleeper=lambda _: None)

    item = adapter.read_current_video()
    assert item.creator == "@seoul_style"
    assert adapter.like_video() is False
    assert adapter.save_video() is False
    assert not any("tap" in c for c in runner.commands)


def test_adb_controller_live_taps_inside_bounds_and_swipes() -> None:
    xml_text = (FIXTURES / "sample_feed_ui.xml").read_text(encoding="utf-8")
    runner = MockAdbRunner(xml_text)
    adapter = AndroidAdbFeedAdapter(dry_run=False, runner=runner, rng=random.Random(1), sleeper=lambda _: None)

    adapter.read_current_video()
    assert adapter.like_video() is True
    assert adapter.save_video() is True
    adapter.next_video()

    taps = [c for c in runner.commands if "tap" in c]
    swipes = [c for c in runner.commands if "swipe" in c]
    assert len(taps) == 2
    assert len(swipes) == 1
    lx, ly = int(taps[0][-2]), int(taps[0][-1])
    sx, sy = int(taps[1][-2]), int(taps[1][-1])
    assert 940 <= lx <= 1044 and 1300 <= ly <= 1404
    assert 940 <= sx <= 1044 and 1640 <= sy <= 1744


def test_adb_controller_raises_on_captcha() -> None:
    xml_text = (FIXTURES / "sample_captcha_ui.xml").read_text(encoding="utf-8")
    runner = MockAdbRunner(xml_text)
    adapter = AndroidAdbFeedAdapter(dry_run=True, runner=runner, sleeper=lambda _: None)
    with pytest.raises(ChallengeDetectedError):
        adapter.read_current_video()
