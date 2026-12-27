# ADR 0002: Multi-Surface Support (Android ADB + Chrome/Edge MV3 Web Extension)

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The user requested Android ADB automation combined with web extension support so the system works cleanly on both mobile (physical Android / emulator) and desktop browser (TikTok Web) using a unified engine.

## Decision
1. **Android ADB Adapter (`adapters/android_adb/`):**
   - Uses `adb` CLI via safe argv lists (`shell=False`) with configurable serial/path.
   - Reads visible UI state via `uiautomator dump` XML parsing (`ui_parser.py`) to extract caption/hashtags/creator, locate Like/Bookmark button bounds dynamically (with fallback layout coordinates from `config/adb_layout.example.json`), and detect CAPTCHA/verification/login prompts.
   - Supports optional `screencap` capture for future/optional CLIP visual topic scoring.
2. **Chrome/Edge MV3 Web Extension (`extensions/web_extension/`):**
   - Runs directly on `https://www.tiktok.com/*` with a floating control overlay (Start / Pause / Stop / Export).
   - Works in **Standalone Mode** (local keyword/hashtag rules) OR **Bridge Mode** (calls `http://127.0.0.1:8765/api/evaluate` on the Python HTTP bridge for shared profiles, optional CLIP scoring, and unified `data/saved/` logging).
3. **Loopback Bridge (`adapters/bridge/`):**
   - Binds strictly to `127.0.0.1` with a per-session random `X-Bridge-Token` generated on startup and read-only HTML status dashboard.

## Consequences
- Both Android and Web share one safety model (`dry_run` default, rate limits, manual CAPTCHA pause), one profile format, and one saved-video storage format.
- Zero external cloud services or exposed network ports are needed.
