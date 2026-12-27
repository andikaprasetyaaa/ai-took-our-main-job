# ADR 0001: Hexagonal (Ports & Adapters) Architecture

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The project needs to support multiple automation surfaces (Android ADB, Chrome/Edge MV3 Web Extension via local bridge, and offline simulation), pluggable content classifiers (keyword/hashtag metadata and optional CLIP visual topics), and local logging without locking core logic to any device or ML framework.

## Decision
Use Hexagonal Architecture under `src/doomscroller/`:
- `domain/` holds pure dataclasses and decision/safety/scoring rules.
- `ports/` defines `Protocol` interfaces (`FeedPort`, `ClassifierPort`, `StoragePort`).
- `application/` orchestrates scrolling, rate limiting, and session tracking.
- `adapters/` implements Android ADB, classifiers, local JSONL/CSV storage, loopback HTTP bridge, simulation, and CLI.

## Consequences
- Core logic and safety guardrails are 100% unit-testable without a phone, browser, GPU, or third-party dependencies.
- Adding future adapters (e.g., Playwright or a new mobile driver) requires zero changes to `domain/` or `application/`.
- All code maintains Python 3.9 compatibility using stdlib as the mandatory runtime baseline.
