# Spec 0001: AI Doom Scroller Automation (Android ADB + Web Extension)

## Goal
Build a modular, safe, local-first short-video curation prototype ("AI doom scroller") that inspects TikTok feeds on **Android (via ADB)** and **Desktop Web (via Chrome/Edge MV3 Extension)**, evaluates each video against configurable non-sensitive interest profiles, performs optional guarded actions (dwell, like, save/bookmark, skip), records structured local logs & saved videos, and tracks project status via a local ticketing board.

## Non-Goals
- No facial inference of race, ethnicity, gender, or personal identity.
- No CAPTCHA/anti-bot/login bypasses.
- No credential/cookie harvesting or external cloud APIs required for baseline operation.

## Functional Requirements
1. **Domain & Safety Rules**
   - `VideoItem`, `InterestProfile`, `ClassificationResult`, `ActionDecision`, `SafetyLimits`, `SessionMetrics`.
   - Actions: `LIKE`, `SAVE`, `LIKE_AND_SAVE`, `SKIP`, `PAUSE_MANUAL`.
   - Challenge/CAPTCHA keyword detector covering English & Indonesian prompts (`verify you are human`, `captcha`, `puzzle`, `verifikasi`, `geser untuk`, `masuk untuk melanjutkan`, `login required`, etc.).
   - Heuristic doom-score (0–100) computed from session duration, skip ratio, match ratio, and scroll velocity.
2. **Classifiers (Pluggable)**
   - `MetadataKeywordClassifier`: hashtags, caption keywords, creator allow/block lists.
   - `ClipTopicClassifier`: optional lazy-loaded OpenCLIP/transformers zero-shot topic matcher (graceful fallback when optional deps aren't installed).
   - `CompositeClassifier`: weighted blend of metadata + visual topic classifiers.
   - `SimulationClassifier`: deterministic sequence for offline tests.
3. **Android ADB Adapter**
   - Safe argv subprocess runner (`shell=False`), serial selection, custom `--adb-path`.
   - `uiautomator dump` XML parser extracting caption, creator, hashtags, Like/Bookmark/Share button bounds, and challenge detection.
   - Human-like swipe/tap with slight coordinate jitter inside button bounds (or fallback `config/adb_layout.example.json`).
   - Optional screenshot capture (`screencap -p`).
4. **Local Storage & Analytics**
   - Append-only `events.jsonl` and formula-safe `events.csv`.
   - Deduplicated `saved_videos.jsonl` (keyed by video URL or creator+caption fingerprint).
   - `session_summary.json` with counts, ratios, and doom score.
5. **Local Loopback Bridge & Web Extension (MV3)**
   - Stdlib `http.server` bound to `127.0.0.1` with random per-session `X-Bridge-Token` (`hmac.compare_digest`).
   - Endpoints: `GET /` (status dashboard), `GET /health`, `POST /api/evaluate`, `POST /api/save`, `GET /api/stats`.
   - Chrome/Edge MV3 extension for `https://www.tiktok.com/*`: Start/Pause/Stop overlay, Standalone or Bridge mode, Dry-Run default, Live Actions opt-in, CAPTCHA pause alert, JSON/CSV export.
6. **CLI**
   - `python -m doomscroller --mode sim|adb|bridge` with profile loading, safety limit flags, and dry-run default.

## Verification Strategy
- Unit tests via `pytest` covering domain rules, rate limiter, classifiers, storage/dedup/CSV-safety, ADB XML parser, ADB controller (mocked runner), and scroll loop service.
- Integration tests covering CLI simulation end-to-end and loopback HTTP bridge auth/evaluate/save/stats.
- JavaScript syntax validation via `node --check` on all Web Extension scripts and JSON validation on `manifest.json` and `config/*.json`.
