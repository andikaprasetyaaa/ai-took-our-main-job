---
name: ticket-system
description: Use whenever planning, starting, updating, blocking, or completing a task in this repository. Maintains a local file-based ticketing system under docs/tickets/ to trace exact project progress, dependencies, files touched, and verification evidence.
---

# Local Project Ticket System Skill

## Purpose
Track exact project progress ("sudah sampai mana update project-nya") directly inside the repository without requiring an external SaaS tracker.

## Source of Truth
- Board overview: `docs/tickets/BOARD.md`
- Individual tickets: `docs/tickets/T-NNN-<slug>.md`

## Status Lifecycle
- `TODO` — Defined and queued; dependencies may still be open.
- `IN_PROGRESS` — Actively being implemented.
- `BLOCKED` — Waiting on a dependency, hardware device, or user decision (document exact blocker).
- `DONE` — All acceptance criteria checked AND verification command output recorded.

## Ticket Template
Every ticket file must include:
- **ID & Title**
- **Status** (`TODO` | `IN_PROGRESS` | `BLOCKED` | `DONE`)
- **Depends On** (list of ticket IDs or `None`)
- **Scope / Files**
- **Acceptance Criteria** (`- [ ]` / `- [x]`)
- **Progress Log** (timestamped notes + exact verification command/result)

## Rules
1. Update ticket status to `IN_PROGRESS` when beginning work on a slice.
2. Never mark a ticket `DONE` until tests/checks pass (follow `verification-before-completion`).
3. Always keep `docs/tickets/BOARD.md` synchronized with individual ticket files.
4. One cohesive vertical slice per ticket; avoid mixing unrelated refactors.
