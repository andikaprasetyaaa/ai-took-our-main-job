# T-003: Ports and Application Services

- **Status:** DONE
- **Depends On:** T-002
- **Scope / Files:**
  - `src/doomscroller/ports/__init__.py`
  - `src/doomscroller/ports/contracts.py`
  - `src/doomscroller/application/__init__.py`
  - `src/doomscroller/application/rate_limiter.py`
  - `src/doomscroller/application/session_tracker.py`
  - `src/doomscroller/application/service.py`

## Acceptance Criteria
- [x] `FeedPort`, `ClassifierPort`, `StoragePort` defined using `typing.Protocol`.
- [x] `RateLimitGuard` enforces max videos, likes, saves, hourly cap, and jitter delays.
- [x] `SessionTracker` tracks counts, elapsed seconds, saved keys, and builds `SessionMetrics`.
- [x] `ScrollLoopService` runs `dry_run=True` by default, halts cleanly on `PAUSE_MANUAL`/limits, logs every event, and saves summary on exit.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented ports and application services. Verified via `test_rate_limiter.py` and `test_scroll_service.py` (3/3 passed).
