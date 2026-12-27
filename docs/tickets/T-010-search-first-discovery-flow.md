# T-010: Search-First Discovery Flow (Android ADB + Web Extension + CLI)

- **Status:** DONE
- **Depends On:** T-006, T-007, T-008
- **Context:** User requested searching a target query *first* before scrolling/liking, instead of cold-scrolling the random For You feed.
- **Scope / Files:**
  - `src/doomscroller/domain/models.py` (`search_queries`, `search_boost`)
  - `src/doomscroller/ports/contracts.py` (`FeedPort.search`)
  - `src/doomscroller/application/service.py` (run search before scroll loop + tag `search_query` metadata)
  - `src/doomscroller/adapters/classifiers/metadata.py` (apply `search_boost` when video came from search, still honoring blocked rules)
  - `src/doomscroller/adapters/android_adb/ui_parser.py` & `controller.py` (`search_bounds`, safe `sanitize_search_query`, `search()`)
  - `src/doomscroller/adapters/simulation/controller.py`
  - `src/doomscroller/adapters/bridge/http_bridge.py`
  - `src/doomscroller/adapters/cli/main.py` (`--search`, `--search-boost`)
  - `config/profiles.example.json` & `config/adb_layout.example.json`
  - `extensions/web_extension/` (Search query input + Search & Start flow)
  - `tests/unit/test_search_first.py`

## Acceptance Criteria
- [x] `--search "<query>"` triggers `feed.search(query)` before the scroll/like/save loop.
- [x] Android ADB `search()` safely sanitizes query text (no shell metacharacters) and searches via UI bounds or fallback ratios.
- [x] Videos discovered from a search query receive optional `search_boost` (default `0.55`) while `blocked_keywords` and `blocked_creators` still skip them.
- [x] Web Extension popup supports entering a search query and launching TikTok search-first curation automatically.
- [x] All pytest tests, CLI sim `--search`, `node --check`, and JSON checks pass.

## Progress Log
- 2026-12-27: Opened T-010 in response to user feedback requesting search-first discovery before liking.
- 2026-12-27: Implemented search-first flow across domain, service, metadata classifier, ADB adapter, bridge, CLI, and MV3 Web Extension. Verified `pytest -v` (30 passed in 0.78s), CLI `--mode sim --search "tokyo fashion"` OK, `node --check` OK (4/4 JS), JSON valid (3/3).
