# T-011: Fix Search Results Video Card Clicking (Web Extension + Android ADB)

- **Status:** DONE
- **Depends On:** T-010
- **Bug Report:** On the TikTok search results page ("dashboard"), the extension stayed on the grid without clicking/opening a video.
- **Root Causes Found:**
  1. Web Extension `DS_START` / overlay `Start` on `/search` called `startLoop()` directly without opening a video first.
  2. `openFirstSearchResultAndStart()` used bare `.click()` without visibility filtering, pointer/mouse events, or fallback direct navigation when React handlers ignore synthetic clicks.
  3. Full navigation to `/@user/video/<id>` reloaded `content.js` and dropped `running = true`.
  4. Android ADB `search()` tapped a fixed ratio without locating `first_video_bounds` in the Videos grid XML or verifying player entry.

## Acceptance Criteria
- [x] Web Extension detects visible search video cards, dispatches full click events, persists `autoStartOnVideo` across navigation, falls back to direct card `href` navigation if modal doesn't open, and routes `Start` on `/search` through video opening.
- [x] Android ADB `ui_parser.py` extracts `first_video_bounds` and `controller.py` re-dumps after tapping Videos tab and verifies player entry (with one lower-row fallback tap if still on grid).
- [x] All pytest tests (including new regression tests), `node --check`, and JSON validation pass.

## Progress Log
- 2026-12-27: Opened T-011 after user reported search dashboard stayed idle without clicking videos.
- 2026-12-27: Fixed `extensions/web_extension/content.js` (`isVideoPlayerOpen`, `findFirstVisibleSearchCard`, `simulateHumanClick`, `autoStartOnVideo` persistence, safe TikTok `/video/` fallback navigation, and `Start` routing on `/search`) plus Android ADB `ui_parser.py` (`first_video_bounds`) & `controller.py` (re-dump after Videos tab + player verification retry). Verified `pytest -v` (31 passed in 0.80s) and `node --check` (4/4 JS OK).
