# T-002: Domain Models and Safety Rules

- **Status:** DONE
- **Depends On:** T-001
- **Scope / Files:**
  - `src/doomscroller/domain/__init__.py`
  - `src/doomscroller/domain/models.py`
  - `src/doomscroller/domain/rules.py`

## Acceptance Criteria
- [x] Pure dataclasses for `VideoItem`, `InterestProfile`, `ClassificationResult`, `ActionDecision`, `SafetyLimits`, `SessionMetrics`, `ActionType`.
- [x] `decide_action()` enforces thresholds, `save_threshold`, challenge detection (`PAUSE_MANUAL`), and returns clear reason metadata.
- [x] `detect_challenge_text()` catches EN/ID CAPTCHA, verification, and login prompts.
- [x] `compute_doom_score()` returns deterministic 0..100 score.
- [x] Zero imports from adapters or third-party packages.

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented `domain/models.py` and `domain/rules.py`. Verified via `python -m pytest tests/unit/test_domain_rules.py` (7/7 passed).
