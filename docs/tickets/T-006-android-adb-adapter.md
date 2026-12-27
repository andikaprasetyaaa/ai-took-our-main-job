# T-006: Android ADB Adapter and UI XML Parser

- **Status:** DONE
- **Depends On:** T-003
- **Scope / Files:**
  - `src/doomscroller/adapters/android_adb/__init__.py`
  - `src/doomscroller/adapters/android_adb/ui_parser.py`
  - `src/doomscroller/adapters/android_adb/controller.py`

## Acceptance Criteria
- [x] `ui_parser.py` parses `uiautomator` XML to extract caption, creator, hashtags, Like/Bookmark/Share bounds, and challenge detection flags.
- [x] `AndroidAdbFeedAdapter` runs `adb` strictly via argv lists (`shell=False`) with pluggable runner for testing.
- [x] Validates device serial and bounds, applies jitter inside button bounds or fallback layout JSON.
- [x] Supports `dry_run=True` (never taps Like/Save), `next_video`, `like_video`, `save_video`, `capture_frame`, and `is_tiktok_foreground`.
- [x] Raises actionable `RuntimeError` if `adb` binary or device is missing.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented `ui_parser.py` and `controller.py`. Verified via `test_adb_ui_parser.py` and `test_adb_controller.py` (8/8 passed with mocked runner; `adb` binary not installed on host PATH).
- 2026-12-27: Added `resolve_adb_path()` auto-detection for standard Android SDK locations (found `C:\Users\andik\AppData\Local\Android\Sdk\platform-tools\adb.exe`); re-ran `python -m pytest -q` (25 passed).
