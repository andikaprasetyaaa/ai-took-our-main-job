# T-005: Local Storage and Analytics

- **Status:** DONE
- **Depends On:** T-002
- **Scope / Files:**
  - `src/doomscroller/adapters/storage/__init__.py`
  - `src/doomscroller/adapters/storage/local_store.py`

## Acceptance Criteria
- [x] Appends events to `events.jsonl` and `events.csv` (neutralizing CSV formula prefixes `=`, `+`, `-`, `@`).
- [x] Saves deduplicated matched/saved items into `saved_videos.jsonl`.
- [x] Writes `session_summary.json` with metrics and doom score.
- [x] Exposes read-only stats snapshot for the local HTTP bridge dashboard.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented `JsonlEventStore` with CSV formula neutralization and deduplication. Verified via `test_local_store.py` (2/2 passed).
