# T-007: Local Loopback Bridge, Config Loader, and CLI

- **Status:** DONE
- **Depends On:** T-003, T-004, T-005, T-006
- **Scope / Files:**
  - `src/doomscroller/config.py`
  - `src/doomscroller/adapters/simulation/__init__.py`
  - `src/doomscroller/adapters/simulation/controller.py`
  - `src/doomscroller/adapters/bridge/__init__.py`
  - `src/doomscroller/adapters/bridge/http_bridge.py`
  - `src/doomscroller/__init__.py`
  - `src/doomscroller/__main__.py`
  - `src/doomscroller/adapters/cli/__init__.py`
  - `src/doomscroller/adapters/cli/main.py`

## Acceptance Criteria
- [x] Bridge binds strictly to `127.0.0.1` with random per-session `X-Bridge-Token` checked via `hmac.compare_digest`.
- [x] Endpoints: `GET /` (escaped status dashboard), `GET /health`, `POST /api/evaluate`, `POST /api/save`, `GET /api/stats`.
- [x] Config loader reads JSON (and optional YAML if PyYAML is installed) cleanly.
- [x] CLI runs `--mode sim`, `--mode adb`, and `--mode bridge` with `dry_run` default and explicit `--live-actions`.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented bridge, config loader, simulator, and CLI. Verified via `test_http_bridge.py` and `test_cli_simulation.py` (3/3 passed).
