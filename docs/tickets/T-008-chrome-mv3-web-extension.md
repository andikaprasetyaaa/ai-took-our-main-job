# T-008: Chrome/Edge MV3 Web Extension

- **Status:** DONE
- **Depends On:** T-007
- **Scope / Files:**
  - `extensions/web_extension/manifest.json`
  - `extensions/web_extension/background.js`
  - `extensions/web_extension/content.js`
  - `extensions/web_extension/content.css`
  - `extensions/web_extension/popup.html`
  - `extensions/web_extension/popup.css`
  - `extensions/web_extension/popup.js`
  - `extensions/web_extension/options.html`
  - `extensions/web_extension/options.js`

## Acceptance Criteria
- [x] Valid Manifest V3 config scoped to `https://www.tiktok.com/*` and `http://127.0.0.1/*`.
- [x] Floating overlay with Start/Pause/Stop, mode indicator, match status, and CAPTCHA pause warning.
- [x] Standalone local keyword/hashtag mode AND Bridge Mode (using user-entered `X-Bridge-Token`).
- [x] Dry-run enabled by default; live Like/Save actions require explicit toggle and respect max counts & jitter.
- [x] Exports saved videos JSON/CSV cleanly using DOM-safe rendering (no unsafe `innerHTML`).

## Progress Log
- 2026-12-27: Ticket created.
- 2026-12-27: Implemented MV3 extension (standalone + bridge + ID/EN selectors + token check). Verified `node --check` passed on all 4 JS files and `manifest.json` parsed cleanly.
