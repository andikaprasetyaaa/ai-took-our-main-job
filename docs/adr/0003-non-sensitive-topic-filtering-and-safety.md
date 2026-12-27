# ADR 0003: Non-Sensitive Topic Filtering & Automation Safety Guardrails

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
Automated short-video curation raises three practical and ethical concerns:
1. Demographic (race/ethnicity/gender) inference from facial pixels is unreliable, biased, and sensitive.
2. Automated liking/saving violates platform Terms of Service and carries shadowban/account-ban risk.
3. Anti-bot challenges (CAPTCHA, verification gates, login walls) must never be bypassed.

## Decision
1. **Interest profiles are topic/metadata-based only:** Filtering relies on user-defined hashtags, caption keywords, creator allow/block lists, and optional zero-shot visual *topic/aesthetic* prompts (e.g., `fashion`, `skincare`, `dance`, `travel`, `food`, `tech`). No facial demographic inference is implemented.
2. **Dry-run by default:** Both CLI/ADB and the Web Extension start with `dry_run=True` (evaluate and log only). Real taps/clicks require explicit `--live-actions` (CLI) or Live Actions toggle (Extension).
3. **Rate limiting & jitter:** `RateLimitGuard` enforces max videos, max likes, max saves per session, max actions per hour, and randomized human-like dwell/interval jitter.
4. **Immediate pause on challenge/CAPTCHA:** Detection triggers `PAUSE_MANUAL` / `ChallengeDetectedError` and halts automated actions until a human resolves the prompt and resumes.
5. **No credential handling:** Login is always manual on the device or browser.

## Consequences
- Higher curation accuracy with transparent match reasons (`matched_tags`, `matched_keywords`, `visual_topic`).
- Lower risk of accidental runaway interactions and explicit respect for human-in-the-loop control.
