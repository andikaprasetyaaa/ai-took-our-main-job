---
name: architect
description: Use when designing, scaffolding, adding adapters, or refactoring folder structure in this repository. Enforces Hexagonal (Clean) Architecture, shallow layout, ADR tracking, Python 3.9 compatibility, and multi-surface boundaries (Android ADB, Web Extension, Local Bridge).
---

# Project Architect Skill

## Architectural Style
Hexagonal Architecture (Ports and Adapters) inside `src/doomscroller/`:

1. `domain/` — Pure entities, value objects, decision rules, challenge detection, and doom-score heuristics. Zero imports from `adapters/`, `application/`, `subprocess`, `http`, or ML libraries.
2. `ports/` — Abstract `Protocol` contracts (`FeedPort`, `ClassifierPort`, `StoragePort`). Depends only on `domain/`.
3. `application/` — Use cases (`ScrollLoopService`, `RateLimitGuard`, `SessionTracker`). Depends only on `domain/` and `ports/`.
4. `adapters/` — Concrete integrations:
   - `android_adb/` (ADB CLI wrapper + `uiautomator` XML parser)
   - `classifiers/` (metadata keyword/hashtag, optional CLIP topic, composite, simulation)
   - `simulation/` (offline feed simulator)
   - `storage/` (JSONL/CSV event logs, saved-video deduplication, session summary)
   - `bridge/` (loopback-only `127.0.0.1` HTTP JSON bridge + read-only status dashboard for the Web Extension)
   - `cli/` (`argparse` entrypoint)
5. `extensions/web_extension/` — Standalone/bridge-connected Chrome/Edge Manifest V3 extension for TikTok Web.

## Rules
- **Dependency rule:** Arrows point inward only (`adapters -> application -> ports -> domain`).
- **Shallow layout:** Keep directory nesting concise and purpose-first; avoid misc/utils dumping grounds.
- **No sensitive facial inference:** Never add race, ethnicity, gender, or identity inference from facial pixels. Filtering uses user-defined metadata/hashtags/captions and optional non-sensitive CLIP/VLM topic prompts.
- **Safety-first automation:** Default to `dry_run=True`, enforce `RateLimitGuard`, pause immediately on any CAPTCHA/verification/login prompt, and never store credentials or bypass access controls.
- **Security hygiene:** Never call `subprocess` with `shell=True`; bind local servers strictly to `127.0.0.1` with session token auth; neutralize untrusted HTML and CSV cells.
- **Python 3.9 compatibility:** Always include `from __future__ import annotations`; avoid `match/case` and runtime `X | Y` unions.
- **ADRs:** Document significant architectural decisions under `docs/adr/NNNN-slug.md` before or alongside structural changes.
