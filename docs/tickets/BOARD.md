# Project Ticket Board

Last updated: 2026-12-27

| ID | Title | Status | Depends On | Primary Area | Verification |
|---|---|---|---|---|---|
| [T-001](T-001-scaffolding-skills-and-docs.md) | Scaffolding, skills, ADRs, spec, and ticket board | DONE | None | `.github/skills/`, `docs/`, `config/` | JSON validation OK (3/3) |
| [T-002](T-002-domain-models-and-safety-rules.md) | Domain models, decision rules, challenge detector, doom score | DONE | T-001 | `src/doomscroller/domain/` | `test_domain_rules.py` (7/7 passed) |
| [T-003](T-003-ports-and-application-services.md) | Ports, RateLimitGuard, SessionTracker, ScrollLoopService | DONE | T-002 | `src/doomscroller/ports/`, `application/` | `test_rate_limiter.py` + `test_scroll_service.py` (3/3 passed) |
| [T-004](T-004-classifiers-and-profiles.md) | Metadata, optional CLIP topic, composite & simulation classifiers | DONE | T-002 | `src/doomscroller/adapters/classifiers/` | `test_classifiers.py` (2/2 passed) |
| [T-005](T-005-storage-and-analytics.md) | JSONL/CSV event store, saved-video dedup & summary export | DONE | T-002 | `src/doomscroller/adapters/storage/` | `test_local_store.py` (2/2 passed) |
| [T-006](T-006-android-adb-adapter.md) | Android ADB controller & `uiautomator` XML parser | DONE | T-003 | `src/doomscroller/adapters/android_adb/` | `test_adb_ui_parser.py` + `test_adb_controller.py` (8/8 passed; physical device not connected here) |
| [T-007](T-007-local-bridge-and-cli.md) | Loopback HTTP bridge, dashboard, config loader & CLI | DONE | T-003, T-004, T-005, T-006 | `src/doomscroller/adapters/bridge/`, `cli/` | `test_http_bridge.py` + `test_cli_simulation.py` (3/3 passed) |
| [T-008](T-008-chrome-mv3-web-extension.md) | Chrome/Edge MV3 web extension for TikTok Web | DONE | T-007 | `extensions/web_extension/` | `node --check` OK (4/4 JS) + `manifest.json` valid |
| [T-009](T-009-tests-and-verification.md) | Automated tests, CLI sim run, JS syntax checks & docs | DONE | T-001..T-008 | `tests/`, `README.md` | `pytest` 25 passed in 0.95s; CLI sim OK |
| [T-010](T-010-search-first-discovery-flow.md) | Search-first discovery flow (ADB + Web Extension + CLI) | DONE | T-006, T-007, T-008 | `adb/`, `service.py`, `metadata.py`, `extensions/` | `pytest` 30 passed in 0.78s; `--search` sim & JS OK |
| [T-011](T-011-fix-search-video-click.md) | Fix search results video card clicking (Web + ADB) | DONE | T-010 | `content.js`, `ui_parser.py`, `controller.py` | `pytest` 31 passed in 0.80s; `node --check` 4/4 OK |

## Progress Summary
- **Total tickets:** 11
- **DONE:** 11
- **IN_PROGRESS:** 0
- **TODO:** 0
- **BLOCKED:** 0

## Follow-Up Verification (Hardware / Browser)
- Android Platform-Tools (`adb`) is not installed on `PATH` on this machine, so live device/emulator testing was mocked in unit tests.
- Load `extensions/web_extension/` via Chrome/Edge Developer Mode to test live DOM selectors against the current TikTok Web layout.
- Install `pip install -e ".[vision]"` if you want to enable optional local OpenCLIP visual topic scoring.
