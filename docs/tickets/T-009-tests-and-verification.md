# T-009: Tests, End-to-End Verification, and README

- **Status:** DONE
- **Depends On:** T-001, T-002, T-003, T-004, T-005, T-006, T-007, T-008
- **Scope / Files:**
  - `tests/fixtures/sample_feed_ui.xml`
  - `tests/fixtures/sample_captcha_ui.xml`
  - `tests/unit/*.py`
  - `tests/integration/*.py`
  - `README.md`

## Acceptance Criteria
- [x] `pytest` passes 100% of unit and integration tests.
- [x] `python -m doomscroller --mode sim --max-videos 6` runs cleanly and writes logs/saved/summary to `data/`.
- [x] `node --check` passes on every `.js` file in `extensions/web_extension/`.
- [x] JSON configs and `manifest.json` parse cleanly.
- [x] `README.md` documents setup for Simulation, Android ADB, Web Extension (Standalone + Bridge), optional CLIP, safety notes, and ticket board usage.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Verified `python -m pytest -v` (25 passed in 0.95s), CLI sim demo (6 seen, 3 matched & saved in dry-run, doom_score=55.0), `node --check` OK (4/4 JS files), JSON validation OK (3/3).
