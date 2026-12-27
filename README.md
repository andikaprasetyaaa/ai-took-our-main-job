<div align="center">

<img src="docs/assets/banner.jpg" alt="AI Took Our Main Job — Doom Scrolling Edition" width="100%" />

# AI Took Our Main Job
### *Doom Scrolling Edition — Because Scrolling Manually Is So 2024*

![Status](https://img.shields.io/badge/Main%20Job-Outsourced%20to%20AI-ff4d6d?style=for-the-badge)
![Tests](https://img.shields.io/badge/pytest-31%20passed-2ea043?style=for-the-badge)
![Mode](https://img.shields.io/badge/default-DRY--RUN-58a6ff?style=for-the-badge)
![Tickets](https://img.shields.io/badge/tickets-11%2F11%20DONE-8957e5?style=for-the-badge)

> *"They said AI would replace software engineers.*
> *Nobody warned us AI would replace our **real** full-time job: **doom scrolling at 2 AM**."*
>
> — Every dev staring at `session_summary.json` after outsourcing their thumb.

</div>

---

## Meme Lore (Why Does This Repo Exist?)

| Era | Human's Main Job | AI's Job |
|---|---|---|
| **2020** | Doom scrolling manually until your thumb gives out | Writing `Hello World` |
| **2024** | Coding while sneaking in scroll breaks | Writing regexes |
| **2026 (`ai-took-our-main-job`)** | Sipping coffee and watching logs roll by | **Search → Watch → Score → Like/Save → Log → Compute Doom Score** |

**Joke aside, the architecture is weirdly serious:** Hexagonal Architecture (Ports & Adapters), a local file-based ticketing system (`docs/tickets/BOARD.md`), a safe Android ADB controller, a Chrome/Edge MV3 Web Extension, a loopback-only HTTP bridge with a live status dashboard, and 31 passing unit & integration tests.

---

## Features

1. **Search-First Discovery Flow (`--search`)** — Searches a target query first on TikTok (instead of waiting on a cold For You feed), opens the first video result, then runs the curation loop.
2. **Android ADB Adapter (`--mode adb`)** — Auto-detects `adb.exe` from `PATH` or default Android SDK locations, runs strictly with `shell=False`, validates device serials, sanitizes search queries, parses `uiautomator` XML for Like/Favorite/Search/Videos tab/First Video Card bounds, and verifies player entry.
3. **Chrome / Edge MV3 Web Extension** (`extensions/web_extension/`) — Runs **Standalone** or connected to the **Local Python Bridge**, featuring **Search & Start**, a floating *Start / Save / Stop* overlay, `autoStartOnVideo` persistence across page navigation, and formula-safe JSON/CSV export.
4. **Local Loopback Bridge + Live Dashboard (`--mode bridge`)** — Stdlib HTTP server strictly bound to `127.0.0.1` with per-session `X-Bridge-Token` auth (`hmac.compare_digest`), tight CORS, and an auto-refreshing HTML status dashboard.
5. **Pluggable Non-Sensitive Classifiers** — Hashtag, caption keyword, creator allow/block lists, `search_boost`, plus optional lazy-loaded **OpenCLIP** scoring for *visual topics/aesthetics* (never demographic facial inference).
6. **Simulation Mode (`--mode sim`)** — Tests the entire pipeline end-to-end in under 1 second with no phone or browser required.
7. **Local Ticketing System** — Tracks features, bug fixes, dependencies, and verification evidence directly in [docs/tickets/BOARD.md](docs/tickets/BOARD.md) (**11/11 tickets `DONE`**).

---

## Ethics & Safety Guardrails

- **No creepy face inference:** Zero inference of race, ethnicity, gender, or identity from facial pixels. Filtering relies strictly on **search queries, hashtags, caption keywords, creator lists, and optional non-sensitive visual topic prompts**.
- **Dry-Run by default:** No real Like/Save taps or clicks are executed unless you explicitly pass `--live-actions` (CLI) or disable *Dry-Run Mode* (Web Extension).
- **CAPTCHA = Manual Pause:** Never bypasses CAPTCHAs, anti-bot gates, or login walls. Detection (EN/ID) halts execution immediately and waits for human resolution.
- **No credential handling:** Login always stays manual on your device or browser.
- **ToS Risk:** Automating likes/saves violates TikTok's Terms of Service and can trigger rate limits, shadowbans, or account suspension. Always test with a throwaway account and conservative limits.

---

## Project Architecture (`Hexagonal / Ports & Adapters`)

```text
Doom Scrolling/
├── .github/skills/          # Architect, ticket-system, and workflow skills
├── docs/
│   ├── assets/banner.jpg    # Official meme banner
│   ├── adr/                 # Architecture Decision Records (0001–0003)
│   ├── specs/               # Technical specification
│   └── tickets/             # Local ticketing board (BOARD.md + T-001..T-011)
├── config/
│   ├── profiles.example.json
│   └── adb_layout.example.json
├── src/doomscroller/
│   ├── domain/              # Entities, rules, challenge detector, doom score
│   ├── ports/               # Protocol contracts (FeedPort, ClassifierPort, StoragePort)
│   ├── application/         # RateLimitGuard, SessionTracker, ScrollLoopService
│   └── adapters/
│       ├── android_adb/     # ADB controller (SDK auto-detect, shell=False) + XML parser
│       ├── classifiers/     # Metadata, optional CLIP topic, composite, simulation
│       ├── simulation/      # Offline demo feed
│       ├── storage/         # JSONL/CSV logs + deduplicated saved_videos.jsonl
│       ├── bridge/          # Loopback 127.0.0.1 HTTP bridge + HTML status dashboard
│       └── cli/             # CLI entrypoint (`python -m doomscroller`)
├── extensions/
│   └── web_extension/       # Chrome/Edge Manifest V3 extension
└── tests/                   # 31 unit & integration tests + XML fixtures
```

---

## Quick Start

Requires **Python 3.9+** (zero mandatory runtime dependencies for `sim`, `adb`, and `bridge` modes).

### 1. Simulation Mode (no phone or browser)

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode sim --search "tokyo fashion" --max-videos 6
```

### 2. Chrome / Edge Web Extension

1. Open `chrome://extensions` (or `edge://extensions`) → enable **Developer mode** → **Load unpacked** → select `extensions/web_extension`.
2. Open `https://www.tiktok.com` and **log in manually**.
3. Click the **Doom Scroller** icon → enter a search query → click **Search & Start**.
4. *(Optional — Live Actions)* Uncheck **Dry-Run Mode** in the popup to actually click Like/Bookmark.
5. *(Optional — Bridge Mode)* Start the local server, then paste `X-Bridge-Token` into the extension's **Options** page:

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode bridge --bridge-port 8765
# Local dashboard: http://127.0.0.1:8765/
```

### 3. Android ADB Mode

1. Connect an Android device (Developer Options → **USB Debugging** enabled) and accept the RSA prompt (or launch an emulator).
2. Open the **TikTok** app manually (logged in).
3. Run dry-run first (`adb.exe` is auto-detected from `PATH` or default Android SDK paths):

```powershell
$env:PYTHONPATH = "src"
python -m doomscroller --mode adb --search "kfashion lookbook" --max-videos 20
```

4. Add `--live-actions` when you're ready for actual Like/Save taps on a test account:

```powershell
python -m doomscroller --mode adb --search "kfashion lookbook" --max-videos 20 --live-actions
```

*(Optional local CLIP visual topic scoring: `pip install -e ".[vision]"` and pass `--capture-frames --use-clip`.)*

---

## Verification & Tests

```powershell
python -m pytest -v
```

- `31 passed` (unit & integration tests)
- `node --check` passes for all scripts in `extensions/web_extension/`
- Full progress log & task history: [docs/tickets/BOARD.md](docs/tickets/BOARD.md)

---

<div align="center">
  <sub><i>Built with coffee, overly serious hexagonal architecture for a doom-scrolling joke, and mild acceptance that AI finally took our real main job.</i></sub>
</div>
