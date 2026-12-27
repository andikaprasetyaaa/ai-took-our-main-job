"""Safe Android ADB FeedPort adapter (argv lists, no shell=True)."""
from __future__ import annotations

import logging
import os
import random
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Tuple

from doomscroller.domain.models import ChallengeDetectedError, VideoItem

from .ui_parser import Bounds, ParsedFeedScreen, parse_ui_dump

logger = logging.getLogger(__name__)

_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_SEARCH_QUERY_RE = re.compile(r"^[A-Za-z0-9 _#-]{1,80}$")
_WM_SIZE_RE = re.compile(r"(\d+)x(\d+)")
_DUMP_REMOTE_PATH = "/sdcard/doomscroller_ui.xml"

DEFAULT_LAYOUT: Dict[str, Any] = {
    "tiktok_packages": ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"],
    "fallback_ratios": {
        "swipe_start": [0.50, 0.78],
        "swipe_end": [0.50, 0.22],
        "like_button": [0.92, 0.58],
        "save_button": [0.92, 0.73],
        "share_button": [0.92, 0.82],
        "search_button": [0.91, 0.08],
        "first_search_result": [0.27, 0.34],
    },
    "swipe_duration_ms_range": [260, 460],
    "tap_jitter_px": 6,
}


def sanitize_search_query(query: str) -> str:
    """Validate search text strictly before sending to Android `input text`."""
    collapsed = " ".join((query or "").strip().split())
    if not collapsed or not _SEARCH_QUERY_RE.match(collapsed):
        raise ValueError(
            "Search query must be 1..80 chars using only letters, digits, spaces, '_', '#', or '-'."
        )
    return collapsed


def validate_serial(serial: str) -> str:
    clean = serial.strip()
    if not clean or not _SERIAL_RE.match(clean):
        raise ValueError(f"Invalid ADB device serial: {serial!r}")
    return clean


def resolve_adb_path(adb_path: str = "adb") -> str:
    """Resolve `adb` via PATH or standard Android SDK locations on Windows/Unix."""
    if shutil.which(adb_path) is not None or Path(adb_path).is_file():
        return adb_path
    if adb_path != "adb":
        return adb_path
    exe_name = "adb.exe" if os.name == "nt" else "adb"
    candidates: List[Path] = []
    for env_key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        val = os.environ.get(env_key)
        if val:
            candidates.append(Path(val) / "platform-tools" / exe_name)
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Android" / "Sdk" / "platform-tools" / exe_name)
    home = Path.home()
    candidates.extend([
        home / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / exe_name,
        home / "Android" / "Sdk" / "platform-tools" / exe_name,
        home / "Library" / "Android" / "sdk" / "platform-tools" / exe_name,
    ])
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return adb_path


class AdbRunner(Protocol):
    def run_text(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, str, str]:
        """Execute an adb argv command and return (returncode, stdout, stderr)."""

    def run_bytes(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, bytes, str]:
        """Execute an adb argv command and return (returncode, stdout_bytes, stderr)."""


class SubprocessAdbRunner:
    """Executes adb commands strictly with shell=False."""

    def run_text(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, str, str]:
        proc = subprocess.run(
            list(args),
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def run_bytes(self, args: Sequence[str], timeout: float = 15.0) -> Tuple[int, bytes, str]:
        proc = subprocess.run(
            list(args),
            shell=False,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        stderr = proc.stderr.decode("utf-8", errors="replace") if proc.stderr else ""
        return proc.returncode, proc.stdout, stderr


class AndroidAdbFeedAdapter:
    """Controls a visible TikTok feed on a connected Android device/emulator via ADB."""

    source_name = "android_adb"

    def __init__(
        self,
        adb_path: str = "adb",
        serial: Optional[str] = None,
        dry_run: bool = True,
        layout: Optional[Dict[str, Any]] = None,
        capture_frames: bool = False,
        captures_dir: Optional[Path] = None,
        runner: Optional[AdbRunner] = None,
        rng: Optional[random.Random] = None,
        sleeper: Callable[[float], None] = time.sleep,
        verify_foreground: bool = True,
    ) -> None:
        self.adb_path = adb_path
        self.serial = validate_serial(serial) if serial else None
        self.dry_run = dry_run
        self.layout: Dict[str, Any] = {**DEFAULT_LAYOUT, **(layout or {})}
        self.capture_frames = capture_frames
        self.captures_dir = Path(captures_dir) if captures_dir else Path("data/captures")
        self._runner: AdbRunner = runner or SubprocessAdbRunner()
        self._uses_real_runner = runner is None
        self._rng = rng or random.Random()
        self._sleeper = sleeper
        self.verify_foreground = verify_foreground

        self._screen_size: Optional[Tuple[int, int]] = None
        self._last_screen: Optional[ParsedFeedScreen] = None

    def _base_cmd(self, *args: str) -> List[str]:
        cmd = [self.adb_path]
        if self.serial:
            cmd.extend(["-s", self.serial])
        cmd.extend(args)
        return cmd

    def _ensure_adb_available(self) -> None:
        if not self._uses_real_runner:
            return
        self.adb_path = resolve_adb_path(self.adb_path)
        if shutil.which(self.adb_path) is None and not Path(self.adb_path).is_file():
            raise RuntimeError(
                f"ADB binary '{self.adb_path}' not found. Install Android Platform-Tools, "
                "add it to PATH, or pass --adb-path /path/to/adb."
            )

    def list_connected_devices(self) -> List[str]:
        self._ensure_adb_available()
        rc, out, err = self._runner.run_text([self.adb_path, "devices"])
        if rc != 0:
            raise RuntimeError(f"`adb devices` failed (rc={rc}): {err.strip()}")
        devices: List[str] = []
        for line in out.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices

    def ensure_device_ready(self) -> str:
        devices = self.list_connected_devices()
        if not devices:
            raise RuntimeError(
                "No authorized Android device detected. Enable USB Debugging, connect your device "
                "or start an emulator, accept the RSA prompt, and re-run `adb devices`."
            )
        if self.serial:
            if self.serial not in devices:
                raise RuntimeError(
                    f"Device serial '{self.serial}' not found among ready devices: {devices}"
                )
            return self.serial
        self.serial = validate_serial(devices[0])
        return self.serial

    def get_screen_size(self) -> Tuple[int, int]:
        if self._screen_size is not None:
            return self._screen_size
        rc, out, err = self._runner.run_text(self._base_cmd("shell", "wm", "size"))
        if rc != 0:
            raise RuntimeError(f"Failed to read screen size (rc={rc}): {err.strip()}")
        matches = _WM_SIZE_RE.findall(out)
        if not matches:
            logger.warning("Could not parse `wm size` output %r; defaulting to 1080x2400", out.strip())
            self._screen_size = (1080, 2400)
        else:
            w, h = matches[-1]
            self._screen_size = (int(w), int(h))
        return self._screen_size

    def is_tiktok_foreground(self) -> bool:
        rc, out, _ = self._runner.run_text(
            self._base_cmd("shell", "dumpsys", "activity", "activities")
        )
        if rc != 0:
            return False
        packages = tuple(self.layout.get("tiktok_packages", DEFAULT_LAYOUT["tiktok_packages"]))
        for line in out.splitlines():
            if "ResumedActivity" in line or "mResumedActivity" in line or "topResumedActivity" in line:
                if any(pkg in line for pkg in packages):
                    return True
        return False

    def _dump_ui_xml(self) -> str:
        rc, _, err = self._runner.run_text(
            self._base_cmd("shell", "uiautomator", "dump", _DUMP_REMOTE_PATH),
            timeout=20.0,
        )
        if rc != 0:
            raise RuntimeError(f"uiautomator dump failed (rc={rc}): {err.strip()}")
        rc, xml_out, err = self._runner.run_text(
            self._base_cmd("shell", "cat", _DUMP_REMOTE_PATH),
            timeout=15.0,
        )
        if rc != 0:
            raise RuntimeError(f"Failed reading UI XML dump (rc={rc}): {err.strip()}")
        return xml_out

    def _capture_frame(self) -> Optional[str]:
        self.captures_dir.mkdir(parents=True, exist_ok=True)
        rc, raw, err = self._runner.run_bytes(
            self._base_cmd("exec-out", "screencap", "-p"),
            timeout=15.0,
        )
        if rc != 0 or not raw.startswith(b"\x89PNG"):
            logger.warning("Skipping frame capture (rc=%s): %s", rc, err.strip())
            return None
        path = self.captures_dir / f"frame_{int(time.time() * 1000)}.png"
        path.write_bytes(raw)
        return str(path)

    def _ratio_point(self, key: str) -> Tuple[int, int]:
        width, height = self.get_screen_size()
        ratios = self.layout.get("fallback_ratios", DEFAULT_LAYOUT["fallback_ratios"])
        rx, ry = ratios[key]
        return (int(round(width * float(rx))), int(round(height * float(ry))))

    def _tap_point(self, x: int, y: int) -> None:
        jitter = int(self.layout.get("tap_jitter_px", 6))
        width, height = self.get_screen_size()
        tx = max(1, min(width - 1, x + (self._rng.randint(-jitter, jitter) if jitter > 0 else 0)))
        ty = max(1, min(height - 1, y + (self._rng.randint(-jitter, jitter) if jitter > 0 else 0)))
        rc, _, err = self._runner.run_text(
            self._base_cmd("shell", "input", "tap", str(tx), str(ty))
        )
        if rc != 0:
            raise RuntimeError(f"ADB tap failed (rc={rc}): {err.strip()}")

    def _tap_bounds_or_fallback(self, bounds: Optional[Bounds], fallback_key: str) -> None:
        jitter = int(self.layout.get("tap_jitter_px", 6))
        if bounds is not None:
            tx, ty = bounds.sample_point(jitter_px=jitter, rng=self._rng)
            rc, _, err = self._runner.run_text(
                self._base_cmd("shell", "input", "tap", str(tx), str(ty))
            )
            if rc != 0:
                raise RuntimeError(f"ADB tap failed (rc={rc}): {err.strip()}")
            return
        fx, fy = self._ratio_point(fallback_key)
        self._tap_point(fx, fy)

    def search(self, query: str) -> bool:
        """Open TikTok Search, submit sanitized query, switch to Videos tab, open first result."""
        safe_query = sanitize_search_query(query)
        self.ensure_device_ready()
        if self.verify_foreground and not self.is_tiktok_foreground():
            raise ChallengeDetectedError(
                reason="tiktok_not_foreground",
                snippet="Open TikTok manually on the device before starting.",
            )

        xml_text = self._dump_ui_xml()
        screen = parse_ui_dump(xml_text, layout=self.layout)
        if screen.challenge_reason:
            raise ChallengeDetectedError(reason=screen.challenge_reason, snippet=screen.raw_text[:200])

        self._tap_bounds_or_fallback(screen.search_bounds, "search_button")
        self._sleeper(1.0)

        encoded_query = safe_query.replace(" ", "%s")
        rc, _, err = self._runner.run_text(
            self._base_cmd("shell", "input", "text", encoded_query)
        )
        if rc != 0:
            raise RuntimeError(f"ADB input text failed (rc={rc}): {err.strip()}")
        rc, _, err = self._runner.run_text(
            self._base_cmd("shell", "input", "keyevent", "66")
        )
        if rc != 0:
            raise RuntimeError(f"ADB enter key failed (rc={rc}): {err.strip()}")
        self._sleeper(2.0)

        results_xml = self._dump_ui_xml()
        results_screen = parse_ui_dump(results_xml, layout=self.layout)
        if results_screen.challenge_reason:
            raise ChallengeDetectedError(
                reason=results_screen.challenge_reason,
                snippet=results_screen.raw_text[:200],
            )
        if results_screen.videos_tab_bounds is not None:
            self._tap_bounds_or_fallback(results_screen.videos_tab_bounds, "first_search_result")
            self._sleeper(1.4)
            results_xml = self._dump_ui_xml()
            results_screen = parse_ui_dump(results_xml, layout=self.layout)
            if results_screen.challenge_reason:
                raise ChallengeDetectedError(
                    reason=results_screen.challenge_reason,
                    snippet=results_screen.raw_text[:200],
                )

        if results_screen.first_video_bounds is not None:
            self._tap_bounds_or_fallback(results_screen.first_video_bounds, "first_search_result")
        else:
            fx, fy = self._ratio_point("first_search_result")
            self._tap_point(fx, fy)
        self._sleeper(1.8)

        # Verify we actually opened the video player; if still on the grid, retry slightly lower.
        verify_xml = self._dump_ui_xml()
        verify_screen = parse_ui_dump(verify_xml, layout=self.layout)
        if verify_screen.challenge_reason:
            raise ChallengeDetectedError(
                reason=verify_screen.challenge_reason,
                snippet=verify_screen.raw_text[:200],
            )
        if verify_screen.like_bounds is None and verify_screen.save_bounds is None:
            width, height = self.get_screen_size()
            self._tap_point(int(round(width * 0.27)), int(round(height * 0.48)))
            self._sleeper(1.6)
        return True

    def read_current_video(self) -> VideoItem:
        self.ensure_device_ready()
        if self.verify_foreground and not self.is_tiktok_foreground():
            raise ChallengeDetectedError(
                reason="tiktok_not_foreground",
                snippet="Open TikTok manually on the device before starting.",
            )
        xml_text = self._dump_ui_xml()
        screen = parse_ui_dump(xml_text, layout=self.layout)
        self._last_screen = screen
        if screen.challenge_reason:
            raise ChallengeDetectedError(
                reason=screen.challenge_reason,
                snippet=screen.raw_text[:200],
            )
        frame_path = self._capture_frame() if self.capture_frames else None
        return VideoItem(
            source=self.source_name,
            caption=screen.caption,
            creator=screen.creator,
            hashtags=screen.hashtags,
            raw_text=screen.raw_text,
            frame_path=frame_path,
        )

    def dwell(self, seconds: float) -> None:
        if seconds > 0:
            self._sleeper(seconds)

    def like_video(self) -> bool:
        if self.dry_run:
            return False
        bounds = self._last_screen.like_bounds if self._last_screen else None
        self._tap_bounds_or_fallback(bounds, "like_button")
        return True

    def save_video(self) -> bool:
        if self.dry_run:
            return False
        bounds = self._last_screen.save_bounds if self._last_screen else None
        self._tap_bounds_or_fallback(bounds, "save_button")
        return True

    def next_video(self) -> None:
        self.ensure_device_ready()
        sx, sy = self._ratio_point("swipe_start")
        ex, ey = self._ratio_point("swipe_end")
        sx += self._rng.randint(-15, 15)
        ex += self._rng.randint(-15, 15)
        dur_range = self.layout.get("swipe_duration_ms_range", [260, 460])
        dur = self._rng.randint(int(dur_range[0]), int(dur_range[1]))
        rc, _, err = self._runner.run_text(
            self._base_cmd("shell", "input", "swipe", str(sx), str(sy), str(ex), str(ey), str(dur))
        )
        if rc != 0:
            raise RuntimeError(f"ADB swipe failed (rc={rc}): {err.strip()}")

    def close(self) -> None:
        self._last_screen = None
